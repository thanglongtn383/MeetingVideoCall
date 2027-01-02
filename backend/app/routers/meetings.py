import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.livekit_service import (
    allowed_sources,
    build_join_token,
    delete_room,
    disconnect_user,
    enforce_user,
    remove_participant,
    user_is_connected,
)
from app.models import (
    ChatMessage,
    JoinRequest,
    Meeting,
    MeetingInvite,
    MeetingParticipant,
    Recording,
    User,
)
from app.org import approver_ids
from app.realtime import hub
from app.schemas import (
    AccessCheckOut,
    ChatMessageIn,
    ChatMessageOut,
    MeetingControlsIn,
    MeetingControlsOut,
    MeetingCreateIn,
    MeetingJoinOut,
    MeetingOut,
    ParticipantControlIn,
)
from app.serializers import meeting_out

router = APIRouter(prefix="/api/meetings", tags=["meetings"])

MEETING_OPTIONS = (joinedload(Meeting.host), selectinload(Meeting.invites).joinedload(MeetingInvite.user))
CODE_LENGTH = 9


def new_code(db: Session) -> str:
    while True:
        code = f"{secrets.randbelow(10 ** CODE_LENGTH):0{CODE_LENGTH}d}"
        if db.scalar(select(Meeting.id).where(Meeting.code == code)) is None:
            return code


def get_meeting_or_404(db: Session, code: str) -> Meeting:
    meeting = db.scalar(select(Meeting).options(*MEETING_OPTIONS).where(Meeting.code == code.strip()))
    if meeting is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy cuộc họp với mã này")
    return meeting


def can_access(db: Session, meeting: Meeting, user: User) -> bool:
    if meeting.host_id == user.id:
        return True
    invited = db.scalar(
        select(MeetingInvite.id).where(MeetingInvite.meeting_id == meeting.id, MeetingInvite.user_id == user.id)
    )
    if invited is not None:
        return True
    approved = db.scalar(
        select(JoinRequest.id).where(
            JoinRequest.meeting_id == meeting.id,
            JoinRequest.requester_id == user.id,
            JoinRequest.status == "approved",
        )
    )
    return approved is not None


def require_host(meeting: Meeting, user: User) -> None:
    if meeting.host_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ người tổ chức mới thực hiện được thao tác này")


def _close_open_participations(db: Session, meeting: Meeting, user_id: int | None, when: datetime) -> None:
    query = select(MeetingParticipant).where(
        MeetingParticipant.meeting_id == meeting.id,
        MeetingParticipant.left_at.is_(None),
    )
    if user_id is not None:
        query = query.where(MeetingParticipant.user_id == user_id)
    for row in db.scalars(query).all():
        row.left_at = when


@router.post("", response_model=MeetingOut, status_code=status.HTTP_201_CREATED)
def create_meeting(
    payload: MeetingCreateIn,
    background: BackgroundTasks,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    invitee_ids = {uid for uid in payload.invitee_ids if uid != me.id}
    if invitee_ids:
        found = db.scalars(
            select(User.id).where(
                User.id.in_(invitee_ids),
                User.is_active == True,
                User.approval_status == "approved",
            )
        ).all()
        if len(found) != len(invitee_ids):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Có người tham gia không hợp lệ")

    meeting = Meeting(
        code=new_code(db),
        title=payload.title.strip(),
        host_id=me.id,
        scheduled_start=payload.scheduled_start,
    )
    db.add(meeting)
    db.flush()
    for uid in invitee_ids:
        db.add(MeetingInvite(meeting_id=meeting.id, user_id=uid))
    db.commit()

    meeting = get_meeting_or_404(db, meeting.code)
    for uid in invitee_ids:
        background.add_task(
            hub.send_to_user,
            uid,
            {"type": "meeting_invite", "data": {"code": meeting.code, "title": meeting.title, "host": me.display_name}},
        )
    return meeting_out(meeting)


@router.get("", response_model=list[MeetingOut])
def list_meetings(me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    invited = select(MeetingInvite.meeting_id).where(MeetingInvite.user_id == me.id)
    meetings = db.scalars(
        select(Meeting)
        .options(*MEETING_OPTIONS)
        .where(Meeting.is_direct == False, or_(Meeting.host_id == me.id, Meeting.id.in_(invited)))
        .order_by(Meeting.created_at.desc())
        .limit(100)
    ).all()
    return [meeting_out(m) for m in meetings]


@router.get("/{code}", response_model=MeetingOut)
def get_meeting(code: str, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    meeting = get_meeting_or_404(db, code)
    if not can_access(db, meeting, me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không được mời vào cuộc họp này")
    return meeting_out(meeting)


@router.post("/{code}/request-access", response_model=AccessCheckOut)
def request_access(
    code: str,
    background: BackgroundTasks,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    if not meeting.is_active:
        raise HTTPException(status.HTTP_410_GONE, "Cuộc họp đã kết thúc")
    if can_access(db, meeting, me):
        return AccessCheckOut(status="allowed", meeting_code=meeting.code)

    existing = db.scalar(
        select(JoinRequest).where(
            JoinRequest.meeting_id == meeting.id,
            JoinRequest.requester_id == me.id,
            JoinRequest.status == "pending",
        )
    )
    if existing is not None:
        return AccessCheckOut(status="pending", request_id=existing.id, meeting_code=meeting.code)

    request = JoinRequest(meeting_id=meeting.id, requester_id=me.id, status="pending")
    db.add(request)
    db.commit()
    db.refresh(request)

    for approver_id in approver_ids(db, meeting.host) - {me.id}:
        background.add_task(
            hub.send_to_user,
            approver_id,
            {
                "type": "join_request",
                "data": {
                    "id": request.id,
                    "meeting_code": meeting.code,
                    "meeting_title": meeting.title,
                    "requester": me.display_name,
                },
            },
        )
    return AccessCheckOut(status="pending", request_id=request.id, meeting_code=meeting.code)


async def _live_participations(db: Session, user_id: int, now: datetime) -> list[tuple[MeetingParticipant, Meeting]]:
    rows = db.execute(
        select(MeetingParticipant, Meeting)
        .join(Meeting, Meeting.id == MeetingParticipant.meeting_id)
        .where(MeetingParticipant.user_id == user_id, MeetingParticipant.left_at.is_(None))
    ).all()
    cache: dict = {}
    live = []
    for row, other in rows:
        if other.is_active and await user_is_connected(other.code, user_id, cache):
            live.append((row, other))
        else:
            row.left_at = now
    db.commit()
    return live


@router.post("/{code}/join", response_model=MeetingJoinOut)
async def join_meeting(
    code: str,
    force: bool = Query(False),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    if not meeting.is_active:
        raise HTTPException(status.HTTP_410_GONE, "Cuộc họp đã kết thúc")
    if not can_access(db, meeting, me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không được mời vào cuộc họp này")
    is_host = meeting.host_id == me.id
    now = datetime.now(timezone.utc)

    live = await _live_participations(db, me.id, now)
    if live and not force:
        if any(other.id == meeting.id for _, other in live):
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                "Tài khoản của bạn đang tham gia cuộc họp này trên thiết bị khác. Đưa thiết bị đó ra và vào tại đây?",
            )
        title = live[0][1].title
        raise HTTPException(
            status.HTTP_409_CONFLICT,
            f'Tài khoản của bạn đang tham gia cuộc họp "{title}" trên thiết bị khác. Rời cuộc họp đó và vào tại đây?',
        )
    if force:
        for row, other in live:
            await disconnect_user(other.code, me.id)
            row.left_at = now
        await disconnect_user(meeting.code, me.id)
        db.commit()

    if meeting.started_at is None:
        meeting.started_at = now
        db.commit()

    previous = db.scalars(
        select(MeetingParticipant)
        .where(MeetingParticipant.meeting_id == meeting.id, MeetingParticipant.user_id == me.id)
        .order_by(MeetingParticipant.id.desc())
    ).first()
    carried_blocks = previous.blocked_sources if previous else ""
    db.add(
        MeetingParticipant(
            meeting_id=meeting.id,
            user_id=me.id,
            joined_at=now,
            blocked_sources=carried_blocks,
        )
    )
    db.commit()

    sources = None if is_host else allowed_sources(_locked_kinds(meeting), _blocked_kinds(carried_blocks))
    token = build_join_token(
        identity=f"{me.id}-{secrets.token_hex(4)}",
        name=me.display_name,
        room=meeting.code,
        is_admin=is_host,
        sources=sources,
    )
    return MeetingJoinOut(
        token=token,
        server_url=settings.livekit_url,
        room=meeting.code,
        is_host=is_host,
        meeting=meeting_out(meeting),
        controls=_controls_out(meeting),
    )


def _locked_kinds(meeting: Meeting) -> set[str]:
    kinds = set()
    if meeting.lock_mic:
        kinds.add("mic")
    if meeting.lock_camera:
        kinds.add("camera")
    if meeting.lock_screen:
        kinds.add("screen")
    return kinds


def _blocked_kinds(raw: str | None) -> set[str]:
    return {item for item in (raw or "").split(",") if item}


def _controls_out(meeting: Meeting) -> MeetingControlsOut:
    return MeetingControlsOut(
        lock_mic=meeting.lock_mic,
        lock_camera=meeting.lock_camera,
        lock_screen=meeting.lock_screen,
        lock_chat=meeting.lock_chat,
    )


def _open_rows(db: Session, meeting: Meeting) -> list[MeetingParticipant]:
    return list(
        db.scalars(
            select(MeetingParticipant).where(
                MeetingParticipant.meeting_id == meeting.id,
                MeetingParticipant.left_at.is_(None),
            )
        ).all()
    )


@router.post("/{code}/controls", response_model=MeetingControlsOut)
async def update_controls(
    code: str,
    payload: MeetingControlsIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    require_host(meeting, me)
    if not meeting.is_active:
        raise HTTPException(status.HTTP_410_GONE, "Cuộc họp đã kết thúc")
    changes = payload.model_dump(exclude_none=True)
    for field, value in changes.items():
        setattr(meeting, field, value)
    db.commit()

    if any(field in changes for field in ("lock_mic", "lock_camera", "lock_screen")):
        locked = _locked_kinds(meeting)
        for row in _open_rows(db, meeting):
            if row.user_id == meeting.host_id:
                continue
            sources = allowed_sources(locked, _blocked_kinds(row.blocked_sources))
            await enforce_user(meeting.code, row.user_id, sources, locked)
    return _controls_out(meeting)


@router.post("/{code}/participants/{identity}/control", status_code=status.HTTP_204_NO_CONTENT)
async def control_participant(
    code: str,
    identity: str,
    payload: ParticipantControlIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    require_host(meeting, me)
    if not meeting.is_active:
        raise HTTPException(status.HTTP_410_GONE, "Cuộc họp đã kết thúc")
    user_part = identity.split("-", 1)[0]
    if not user_part.isdigit():
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy người tham gia")
    user_id = int(user_part)
    if user_id == meeting.host_id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không thể điều khiển chính người tổ chức")
    row = next((item for item in _open_rows(db, meeting) if item.user_id == user_id), None)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Người này không còn trong phòng")

    verb, kind = payload.action.split("_", 1)
    locked = _locked_kinds(meeting)
    blocked = _blocked_kinds(row.blocked_sources)
    if verb == "mute":
        await enforce_user(meeting.code, user_id, allowed_sources(locked, blocked), {kind})
    else:
        if verb == "block":
            blocked.add(kind)
        else:
            blocked.discard(kind)
        row.blocked_sources = ",".join(sorted(blocked))
        db.commit()
        await enforce_user(meeting.code, user_id, allowed_sources(locked, blocked), {kind} if verb == "block" else None)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{code}/leave", status_code=status.HTTP_204_NO_CONTENT)
def leave_meeting(code: str, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    meeting = get_meeting_or_404(db, code)
    _close_open_participations(db, meeting, me.id, datetime.now(timezone.utc))
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/{code}/end", status_code=status.HTTP_204_NO_CONTENT)
def end_meeting(
    code: str,
    background: BackgroundTasks,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    require_host(meeting, me)
    now = datetime.now(timezone.utc)
    meeting.is_active = False
    meeting.ended_at = now
    _close_open_participations(db, meeting, None, now)
    running = db.scalars(
        select(Recording).where(Recording.meeting_id == meeting.id, Recording.status == "recording")
    ).all()
    for recording in running:
        recording.status = "interrupted"
        recording.ended_at = now
    db.commit()
    background.add_task(delete_room, meeting.code)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{code}/messages", response_model=list[ChatMessageOut])
def list_messages(
    code: str,
    limit: int = Query(default=100, ge=1, le=500),
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    if not can_access(db, meeting, me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không được mời vào cuộc họp này")
    messages = db.scalars(
        select(ChatMessage)
        .where(ChatMessage.meeting_id == meeting.id)
        .order_by(ChatMessage.id.desc())
        .limit(limit)
    ).all()
    return [ChatMessageOut.model_validate(m) for m in reversed(messages)]


@router.post("/{code}/messages", response_model=ChatMessageOut, status_code=status.HTTP_201_CREATED)
def create_message(
    code: str,
    payload: ChatMessageIn,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    if not can_access(db, meeting, me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không được mời vào cuộc họp này")
    if not meeting.is_active:
        raise HTTPException(status.HTTP_410_GONE, "Cuộc họp đã kết thúc")
    if meeting.lock_chat and me.id != meeting.host_id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Người tổ chức đã khóa chat trong cuộc họp này")
    text = payload.text.strip()
    if not text:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Tin nhắn không được để trống")
    message = ChatMessage(meeting_id=meeting.id, sender_id=me.id, sender_name=me.display_name, text=text)
    db.add(message)
    db.commit()
    db.refresh(message)
    return ChatMessageOut.model_validate(message)


@router.post("/{code}/participants/{identity}/remove", status_code=status.HTTP_204_NO_CONTENT)
async def remove_meeting_participant(
    code: str,
    identity: str,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    require_host(meeting, me)
    if identity.startswith(f"{me.id}-"):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không thể đưa chính mình ra khỏi cuộc họp")
    try:
        await remove_participant(meeting.code, identity)
    except Exception:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không thể đưa người tham gia ra khỏi phòng")
    user_part = identity.split("-", 1)[0]
    if user_part.isdigit():
        _close_open_participations(db, meeting, int(user_part), datetime.now(timezone.utc))
        db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

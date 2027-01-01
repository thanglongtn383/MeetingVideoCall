import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.livekit_service import build_join_token, delete_room, remove_participant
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
    MeetingCreateIn,
    MeetingJoinOut,
    MeetingOut,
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


@router.post("/{code}/join", response_model=MeetingJoinOut)
def join_meeting(code: str, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    meeting = get_meeting_or_404(db, code)
    if not meeting.is_active:
        raise HTTPException(status.HTTP_410_GONE, "Cuộc họp đã kết thúc")
    if not can_access(db, meeting, me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không được mời vào cuộc họp này")
    is_host = meeting.host_id == me.id

    if meeting.started_at is None:
        meeting.started_at = datetime.now(timezone.utc)
        db.commit()

    open_row = db.scalar(
        select(MeetingParticipant.id).where(
            MeetingParticipant.meeting_id == meeting.id,
            MeetingParticipant.user_id == me.id,
            MeetingParticipant.left_at.is_(None),
        )
    )
    if open_row is None:
        db.add(MeetingParticipant(meeting_id=meeting.id, user_id=me.id))
        db.commit()

    token = build_join_token(
        identity=f"{me.id}-{secrets.token_hex(4)}",
        name=me.display_name,
        room=meeting.code,
        is_admin=is_host,
    )
    return MeetingJoinOut(
        token=token,
        server_url=settings.livekit_url,
        room=meeting.code,
        is_host=is_host,
        meeting=meeting_out(meeting),
    )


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
    return Response(status_code=status.HTTP_204_NO_CONTENT)

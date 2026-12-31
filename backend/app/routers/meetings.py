import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from app.config import settings
from app.database import get_db
from app.deps import get_current_user
from app.livekit_service import (
    build_join_token,
    delete_room,
    remove_participant,
    start_recording,
    stop_recording,
)
from app.models import ChatMessage, Meeting, MeetingInvite, Recording, User
from app.realtime import hub
from app.schemas import (
    ChatMessageIn,
    ChatMessageOut,
    MeetingCreateIn,
    MeetingJoinOut,
    MeetingOut,
    RecordingOut,
    UserOut,
)

router = APIRouter(prefix="/api/meetings", tags=["meetings"])

MEETING_OPTIONS = (joinedload(Meeting.host), selectinload(Meeting.invites).joinedload(MeetingInvite.user))


def new_code() -> str:
    raw = secrets.token_hex(6)
    return f"{raw[:4]}-{raw[4:8]}-{raw[8:]}"


def to_meeting_out(meeting: Meeting) -> MeetingOut:
    return MeetingOut(
        id=meeting.id,
        code=meeting.code,
        title=meeting.title,
        host=UserOut.model_validate(meeting.host),
        scheduled_start=meeting.scheduled_start,
        is_direct=meeting.is_direct,
        is_active=meeting.is_active,
        created_at=meeting.created_at,
        invitees=[UserOut.model_validate(invite.user) for invite in meeting.invites],
    )


def get_meeting_or_404(db: Session, code: str) -> Meeting:
    meeting = db.scalar(select(Meeting).options(*MEETING_OPTIONS).where(Meeting.code == code))
    if meeting is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy cuộc họp")
    return meeting


def can_access(db: Session, meeting: Meeting, user: User) -> bool:
    if meeting.host_id == user.id:
        return True
    invite_id = db.scalar(
        select(MeetingInvite.id).where(MeetingInvite.meeting_id == meeting.id, MeetingInvite.user_id == user.id)
    )
    return invite_id is not None


def require_host(meeting: Meeting, user: User) -> None:
    if meeting.host_id != user.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ người tổ chức mới thực hiện được thao tác này")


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
            select(User.id).where(User.id.in_(invitee_ids), User.is_active == True)
        ).all()
        if len(found) != len(invitee_ids):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Có người tham gia không hợp lệ")

    meeting = Meeting(
        code=new_code(),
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
    return to_meeting_out(meeting)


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
    return [to_meeting_out(m) for m in meetings]


@router.get("/{code}", response_model=MeetingOut)
def get_meeting(code: str, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    meeting = get_meeting_or_404(db, code)
    if not can_access(db, meeting, me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không được mời vào cuộc họp này")
    return to_meeting_out(meeting)


@router.post("/{code}/join", response_model=MeetingJoinOut)
def join_meeting(code: str, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    meeting = get_meeting_or_404(db, code)
    if not meeting.is_active:
        raise HTTPException(status.HTTP_410_GONE, "Cuộc họp đã kết thúc")
    if not can_access(db, meeting, me):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không được mời vào cuộc họp này")
    is_host = meeting.host_id == me.id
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
        meeting=to_meeting_out(meeting),
    )


@router.post("/{code}/end", status_code=status.HTTP_204_NO_CONTENT)
def end_meeting(
    code: str,
    background: BackgroundTasks,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    require_host(meeting, me)
    meeting.is_active = False
    db.commit()
    background.add_task(delete_room, meeting.code)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{code}/recordings", response_model=list[RecordingOut])
def list_recordings(code: str, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    meeting = get_meeting_or_404(db, code)
    require_host(meeting, me)
    return db.scalars(
        select(Recording).where(Recording.meeting_id == meeting.id).order_by(Recording.created_at.desc())
    ).all()


@router.post("/{code}/recordings", response_model=RecordingOut, status_code=status.HTTP_201_CREATED)
async def start_meeting_recording(
    code: str,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    require_host(meeting, me)
    if not meeting.is_active:
        raise HTTPException(status.HTTP_410_GONE, "Cuộc họp đã kết thúc")
    running = db.scalar(
        select(Recording.id).where(Recording.meeting_id == meeting.id, Recording.status == "recording")
    )
    if running is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Cuộc họp đang được ghi hình")
    file_name = f"{meeting.code}-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.mp4"
    egress_id = await start_recording(meeting.code, file_name)
    recording = Recording(
        meeting_id=meeting.id,
        egress_id=egress_id,
        file_name=file_name,
        status="recording",
        started_by=me.id,
    )
    db.add(recording)
    db.commit()
    db.refresh(recording)
    return recording


@router.post("/{code}/recordings/{recording_id}/stop", response_model=RecordingOut)
async def stop_meeting_recording(
    code: str,
    recording_id: int,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    require_host(meeting, me)
    recording = db.scalar(
        select(Recording).where(Recording.id == recording_id, Recording.meeting_id == meeting.id)
    )
    if recording is None or recording.status != "recording":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không có bản ghi đang chạy")
    await stop_recording(recording.egress_id)
    recording.status = "stopped"
    db.commit()
    db.refresh(recording)
    return recording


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

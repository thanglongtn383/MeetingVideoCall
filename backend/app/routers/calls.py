from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_user
from app.models import Meeting, MeetingInvite, User
from app.realtime import hub
from app.routers.friends import are_friends
from app.routers.meetings import get_meeting_or_404, new_code

router = APIRouter(prefix="/api/calls", tags=["calls"])


@router.post("/{friend_id}", status_code=status.HTTP_201_CREATED)
def start_call(
    friend_id: int,
    background: BackgroundTasks,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if friend_id == me.id or not are_friends(db, me.id, friend_id):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ có thể gọi bạn bè")
    friend = db.get(User, friend_id)
    if friend is None or not friend.is_active or friend.approval_status != "approved":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy người dùng")

    meeting = Meeting(
        code=new_code(db),
        title=f"Cuộc gọi từ {me.display_name}",
        host_id=me.id,
        is_direct=True,
    )
    db.add(meeting)
    db.flush()
    db.add(MeetingInvite(meeting_id=meeting.id, user_id=friend.id))
    db.commit()

    background.add_task(
        hub.send_to_user,
        friend.id,
        {"type": "call_invite", "data": {"code": meeting.code, "caller": me.display_name, "caller_id": me.id}},
    )
    return {"code": meeting.code}


@router.post("/{code}/decline", status_code=status.HTTP_204_NO_CONTENT)
def decline_call(
    code: str,
    background: BackgroundTasks,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    meeting = get_meeting_or_404(db, code)
    if not meeting.is_direct or meeting.host_id == me.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không phải cuộc gọi đến")
    invited = db.scalar(
        select(MeetingInvite.id).where(MeetingInvite.meeting_id == meeting.id, MeetingInvite.user_id == me.id)
    )
    if invited is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không nhận được cuộc gọi này")
    meeting.is_active = False
    meeting.ended_at = datetime.now(timezone.utc)
    db.commit()
    background.add_task(
        hub.send_to_user,
        meeting.host_id,
        {"type": "call_declined", "data": {"code": meeting.code, "by": me.display_name}},
    )

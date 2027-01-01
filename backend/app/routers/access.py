from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import get_current_user
from app.models import JoinRequest, Meeting, User
from app.org import approver_ids
from app.realtime import hub
from app.schemas import JoinRequestOut
from app.serializers import join_request_out

router = APIRouter(prefix="/api/join-requests", tags=["join-requests"])

REQUEST_OPTIONS = (
    joinedload(JoinRequest.meeting),
    joinedload(JoinRequest.requester),
)


def _load(db: Session, request_id: int) -> JoinRequest:
    request = db.scalar(select(JoinRequest).options(*REQUEST_OPTIONS).where(JoinRequest.id == request_id))
    if request is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy yêu cầu")
    return request


@router.get("/pending", response_model=list[JoinRequestOut])
def pending_requests(me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    requests = db.scalars(
        select(JoinRequest)
        .options(*REQUEST_OPTIONS)
        .join(Meeting, Meeting.id == JoinRequest.meeting_id)
        .where(JoinRequest.status == "pending", Meeting.is_active == True)
        .order_by(JoinRequest.created_at)
    ).all()
    visible = []
    for request in requests:
        if me.id in approver_ids(db, request.meeting.host):
            visible.append(join_request_out(request))
    return visible


@router.get("/{request_id}", response_model=JoinRequestOut)
def read_request(request_id: int, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    request = _load(db, request_id)
    if request.requester_id != me.id and me.id not in approver_ids(db, request.meeting.host):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Bạn không có quyền xem yêu cầu này")
    return join_request_out(request)


def _decide(
    request_id: int,
    approve: bool,
    background: BackgroundTasks,
    me: User,
    db: Session,
) -> JoinRequestOut:
    request = _load(db, request_id)
    if me.id not in approver_ids(db, request.meeting.host):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ trưởng phòng hoặc người tổ chức mới được phê duyệt")
    if request.status != "pending":
        raise HTTPException(status.HTTP_409_CONFLICT, "Yêu cầu này đã được xử lý")
    if not request.meeting.is_active:
        raise HTTPException(status.HTTP_410_GONE, "Cuộc họp đã kết thúc")

    request.status = "approved" if approve else "denied"
    request.decided_by_id = me.id
    request.decided_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(request)

    background.add_task(
        hub.send_to_user,
        request.requester_id,
        {
            "type": "join_request_decided",
            "data": {
                "id": request.id,
                "status": request.status,
                "meeting_code": request.meeting.code,
                "by": me.display_name,
            },
        },
    )
    return join_request_out(request)


@router.post("/{request_id}/approve", response_model=JoinRequestOut)
def approve_request(
    request_id: int,
    background: BackgroundTasks,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _decide(request_id, True, background, me, db)


@router.post("/{request_id}/deny", response_model=JoinRequestOut)
def deny_request(
    request_id: int,
    background: BackgroundTasks,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    return _decide(request_id, False, background, me, db)

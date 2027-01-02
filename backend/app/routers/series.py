from datetime import datetime, timezone

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response, status
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.deps import get_current_user
from app.models import Meeting, MeetingSeries, MeetingSeriesInvite, User
from app.realtime import hub
from app.schemas import SeriesIn, SeriesOut, UserOut
from app.serializers import as_utc
from app.series_service import cancel_series, ensure_series_meetings

router = APIRouter(prefix="/api/series", tags=["series"])


def _series_out(db: Session, series: MeetingSeries, now: datetime) -> SeriesOut:
    next_meeting = db.scalar(
        select(Meeting)
        .where(
            Meeting.series_id == series.id,
            Meeting.started_at.is_(None),
            Meeting.scheduled_start >= now,
        )
        .order_by(Meeting.scheduled_start)
        .limit(1)
    )
    return SeriesOut(
        id=series.id,
        title=series.title,
        weekdays=[int(part) for part in series.weekdays.split(",") if part],
        start_time=series.start_time,
        start_date=series.start_date,
        end_date=series.end_date,
        is_active=series.is_active,
        host=UserOut.model_validate(series.host),
        invitees=[UserOut.model_validate(row.user) for row in series.invitees],
        next_meeting_code=next_meeting.code if next_meeting else None,
        next_start=as_utc(next_meeting.scheduled_start) if next_meeting else None,
    )


def _load(db: Session, series_id: int) -> MeetingSeries | None:
    return db.scalar(
        select(MeetingSeries)
        .options(selectinload(MeetingSeries.host), selectinload(MeetingSeries.invitees))
        .where(MeetingSeries.id == series_id)
    )


@router.post("", response_model=SeriesOut, status_code=status.HTTP_201_CREATED)
def create_series(
    payload: SeriesIn,
    background: BackgroundTasks,
    me: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.end_date is not None and payload.end_date < payload.start_date:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ngày kết thúc phải sau ngày bắt đầu")
    days = sorted(set(payload.weekdays))
    if any(day < 0 or day > 6 for day in days):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Ngày trong tuần không hợp lệ")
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

    series = MeetingSeries(
        host_id=me.id,
        title=payload.title.strip(),
        weekdays=",".join(str(day) for day in days),
        start_time=payload.start_time,
        start_date=payload.start_date.isoformat(),
        end_date=payload.end_date.isoformat() if payload.end_date else None,
    )
    db.add(series)
    db.flush()
    for uid in invitee_ids:
        db.add(MeetingSeriesInvite(series_id=series.id, user_id=uid))
    db.commit()
    now = datetime.now(timezone.utc)
    series = _load(db, series.id)
    ensure_series_meetings(db, series, now)
    out = _series_out(db, series, now)
    for uid in invitee_ids:
        background.add_task(
            hub.send_to_user,
            uid,
            {
                "type": "meeting_invite",
                "data": {"code": out.next_meeting_code or "", "title": series.title, "host": me.display_name},
            },
        )
    return out


@router.get("", response_model=list[SeriesOut])
def list_series(me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    invited = select(MeetingSeriesInvite.series_id).where(MeetingSeriesInvite.user_id == me.id)
    rows = db.scalars(
        select(MeetingSeries)
        .options(selectinload(MeetingSeries.host), selectinload(MeetingSeries.invitees))
        .where(
            MeetingSeries.is_active == True,
            or_(MeetingSeries.host_id == me.id, MeetingSeries.id.in_(invited)),
        )
        .order_by(MeetingSeries.start_date, MeetingSeries.id)
    ).all()
    now = datetime.now(timezone.utc)
    return [_series_out(db, row, now) for row in rows]


@router.delete("/{series_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_series(series_id: int, me: User = Depends(get_current_user), db: Session = Depends(get_db)):
    series = db.get(MeetingSeries, series_id)
    if series is None or not series.is_active:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy lịch định kỳ")
    if series.host_id != me.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ người tổ chức mới hủy được lịch định kỳ")
    cancel_series(db, series)
    return Response(status_code=status.HTTP_204_NO_CONTENT)

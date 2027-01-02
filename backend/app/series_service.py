from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.database import SessionLocal
from app.models import JoinRequest, Meeting, MeetingInvite, MeetingSeries
from app.routers.meetings import new_code
from app.settings_service import get_settings

APP_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
HORIZON_DAYS = 56
GRACE = timedelta(minutes=5)


def parse_weekdays(raw: str) -> list[int]:
    return sorted({int(part) for part in raw.split(",") if part.strip() != ""})


def format_weekdays(days: list[int]) -> str:
    return ",".join(str(day) for day in sorted(set(days)))


def as_utc_aware(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _local_start(day: date, start_time: str) -> datetime:
    hour, minute = (int(part) for part in start_time.split(":"))
    return datetime.combine(day, time(hour, minute), tzinfo=APP_TZ)


def series_occurrences(series: MeetingSeries, now: datetime) -> list[datetime]:
    today_local = now.astimezone(APP_TZ).date()
    first = max(date.fromisoformat(series.start_date), today_local)
    last = today_local + timedelta(days=HORIZON_DAYS)
    if series.end_date:
        last = min(last, date.fromisoformat(series.end_date))
    days = set(parse_weekdays(series.weekdays))
    starts: list[datetime] = []
    current = first
    while current <= last:
        if current.weekday() in days:
            starts.append(_local_start(current, series.start_time).astimezone(timezone.utc))
        current += timedelta(days=1)
    return starts


def ensure_series_meetings(db: Session, series: MeetingSeries, now: datetime | None = None) -> int:
    now = now or datetime.now(timezone.utc)
    if not series.is_active:
        return 0
    invitee_ids = [row.user_id for row in series.invitees]
    existing = {
        as_utc_aware(start)
        for start in db.scalars(
            select(Meeting.scheduled_start).where(Meeting.series_id == series.id)
        ).all()
    }
    created = 0
    for start in series_occurrences(series, now):
        if start in existing or start < now - GRACE:
            continue
        meeting = Meeting(
            code=new_code(db),
            title=series.title,
            host_id=series.host_id,
            scheduled_start=start,
            series_id=series.id,
        )
        db.add(meeting)
        db.flush()
        for uid in invitee_ids:
            db.add(MeetingInvite(meeting_id=meeting.id, user_id=uid))
        created += 1
    if created:
        db.commit()
    return created


def ensure_all_series(db: Session, now: datetime | None = None) -> int:
    total = 0
    for series in db.scalars(select(MeetingSeries).where(MeetingSeries.is_active == True)).all():
        total += ensure_series_meetings(db, series, now)
    return total


def cancel_series(db: Session, series: MeetingSeries, now: datetime | None = None) -> int:
    now = now or datetime.now(timezone.utc)
    series.is_active = False
    future_ids = [
        row
        for row in db.scalars(
            select(Meeting.id).where(
                Meeting.series_id == series.id,
                Meeting.started_at.is_(None),
                Meeting.scheduled_start > now,
            )
        ).all()
    ]
    if future_ids:
        db.execute(delete(JoinRequest).where(JoinRequest.meeting_id.in_(future_ids)))
        db.execute(delete(MeetingInvite).where(MeetingInvite.meeting_id.in_(future_ids)))
        db.execute(delete(Meeting).where(Meeting.id.in_(future_ids)))
    db.commit()
    return len(future_ids)


def due_reminders(db: Session, now: datetime | None = None) -> list[tuple[list[int], dict]]:
    now = now or datetime.now(timezone.utc)
    minutes = get_settings(db)["reminder_minutes"]
    if minutes <= 0:
        return []
    horizon = now + timedelta(minutes=minutes)
    meetings = db.scalars(
        select(Meeting).where(
            Meeting.started_at.is_(None),
            Meeting.ended_at.is_(None),
            Meeting.reminded_at.is_(None),
            Meeting.is_direct == False,
            Meeting.scheduled_start.is_not(None),
            Meeting.scheduled_start > now,
            Meeting.scheduled_start <= horizon,
        )
    ).all()
    deliveries: list[tuple[list[int], dict]] = []
    for meeting in meetings:
        claimed = db.execute(
            update(Meeting)
            .where(Meeting.id == meeting.id, Meeting.reminded_at.is_(None))
            .values(reminded_at=now)
        ).rowcount
        if claimed != 1:
            continue
        recipients = {meeting.host_id} | {invite.user_id for invite in meeting.invites}
        recipients = {uid for uid in recipients if uid is not None}
        start_local = as_utc_aware(meeting.scheduled_start).astimezone(APP_TZ)
        payload = {
            "type": "meeting_reminder",
            "data": {
                "code": meeting.code,
                "title": meeting.title,
                "start": start_local.isoformat(),
                "minutes": minutes,
            },
        }
        deliveries.append((sorted(recipients), payload))
    db.commit()
    return deliveries


def run_reminders_once() -> list[tuple[list[int], dict]]:
    with SessionLocal() as db:
        return due_reminders(db)


def run_generation_once() -> int:
    with SessionLocal() as db:
        return ensure_all_series(db)

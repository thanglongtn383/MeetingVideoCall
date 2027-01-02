import math
from datetime import datetime, timedelta, timezone

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import LoginFailure

RETENTION = timedelta(days=1)


def _aware(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def retry_after(db: Session, key: str, max_failures: int, window_seconds: int) -> int | None:
    now = datetime.now(timezone.utc)
    since = now - timedelta(seconds=window_seconds)
    times = [
        _aware(value)
        for value in db.scalars(
            select(LoginFailure.failed_at)
            .where(LoginFailure.key == key, LoginFailure.failed_at > since)
            .order_by(LoginFailure.failed_at)
        ).all()
    ]
    if len(times) < max_failures:
        return None
    release_at = times[len(times) - max_failures] + timedelta(seconds=window_seconds)
    return max(1, math.ceil((release_at - now).total_seconds()))


def record_failure(db: Session, key: str) -> None:
    now = datetime.now(timezone.utc)
    db.execute(delete(LoginFailure).where(LoginFailure.failed_at < now - RETENTION))
    db.add(LoginFailure(key=key, failed_at=now))
    db.commit()


def reset(db: Session, key: str) -> None:
    db.execute(delete(LoginFailure).where(LoginFailure.key == key))
    db.commit()


def clear_all(db: Session) -> None:
    db.execute(delete(LoginFailure))
    db.commit()

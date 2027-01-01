import os
from datetime import datetime, timedelta, timezone
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.database import SessionLocal
from app.models import Recording
from app.settings_service import get_settings


def storage_dir() -> Path:
    path = Path(settings.recordings_path)
    path.mkdir(parents=True, exist_ok=True)
    return path


def file_path(recording: Recording) -> Path:
    return storage_dir() / recording.file_name


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def purge_expired_recordings(db: Session) -> int:
    days = get_settings(db)["recording_retention_days"]
    if days <= 0:
        return 0
    cutoff = datetime.now(timezone.utc) - timedelta(days=days)
    rows = db.scalars(select(Recording).where(Recording.status != "recording")).all()
    expired = [row for row in rows if _as_utc(row.started_at) < cutoff]
    for row in expired:
        path = file_path(row)
        if path.exists():
            os.remove(path)
        db.delete(row)
    db.commit()
    return len(expired)


def run_purge_once() -> int:
    with SessionLocal() as db:
        return purge_expired_recordings(db)

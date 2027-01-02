from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings as env
from app.models import SystemSetting

BOOL_KEYS = ("allow_self_register", "require_registration_approval", "recording_enabled")
INT_KEYS = ("login_max_failures", "login_lock_minutes", "recording_retention_days", "max_devices", "reminder_minutes")
TEXT_KEYS = ("company_name",)
ALL_KEYS = TEXT_KEYS + BOOL_KEYS + INT_KEYS


def _default(key: str):
    defaults = {
        "company_name": "MeetHub",
        "allow_self_register": env.allow_self_register,
        "require_registration_approval": True,
        "login_max_failures": 5,
        "login_lock_minutes": 15,
        "recording_enabled": True,
        "recording_retention_days": 0,
        "max_devices": 2,
        "reminder_minutes": 10,
    }
    return defaults[key]


def _decode(key: str, raw: str):
    if key in BOOL_KEYS:
        return raw == "true"
    if key in INT_KEYS:
        return int(raw)
    return raw


def _encode(value) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    return str(value)


def get_settings(db: Session) -> dict:
    stored = {row.key: row.value for row in db.scalars(select(SystemSetting)).all()}
    return {
        key: _decode(key, stored[key]) if key in stored else _default(key)
        for key in ALL_KEYS
    }


def update_settings(db: Session, changes: dict) -> dict:
    for key, value in changes.items():
        if key not in ALL_KEYS or value is None:
            continue
        row = db.get(SystemSetting, key)
        if row is None:
            db.add(SystemSetting(key=key, value=_encode(value)))
        else:
            row.value = _encode(value)
    db.commit()
    return get_settings(db)

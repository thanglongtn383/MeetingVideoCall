from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.models import UserSession
from app.settings_service import get_settings

REVOKE_MESSAGES = {
    "new_login": "Tài khoản vừa đăng nhập trên thiết bị khác nên phiên này đã bị đăng xuất.",
    "user": "Phiên này đã được đăng xuất.",
    "admin": "Quản trị viên đã đăng xuất phiên này.",
    "password": "Mật khẩu vừa được đổi nên phiên này đã bị đăng xuất.",
}
TOUCH_INTERVAL = timedelta(minutes=5)
OS_NAMES = (
    ("Android", "Android"),
    ("iPhone", "iPhone"),
    ("iPad", "iPad"),
    ("Windows", "Windows"),
    ("Macintosh", "macOS"),
    ("Linux", "Linux"),
)
BROWSER_NAMES = (
    ("Edg/", "Edge"),
    ("OPR/", "Opera"),
    ("Chrome/", "Chrome"),
    ("Firefox/", "Firefox"),
    ("Safari/", "Safari"),
)


def _as_utc(value: datetime) -> datetime:
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def _lifetime_start() -> datetime:
    return datetime.now(timezone.utc) - timedelta(minutes=settings.jwt_expire_minutes)


def is_alive(session: UserSession) -> bool:
    return session.revoked_at is None and _as_utc(session.created_at) >= _lifetime_start()


def active_sessions(db: Session, user_id: int) -> list[UserSession]:
    rows = db.scalars(
        select(UserSession)
        .where(UserSession.user_id == user_id, UserSession.revoked_at.is_(None))
        .order_by(UserSession.created_at)
    ).all()
    return [row for row in rows if is_alive(row)]


def revoke(session: UserSession, reason: str) -> None:
    if session.revoked_at is None:
        session.revoked_at = datetime.now(timezone.utc)
        session.revoke_reason = reason


def open_session(db: Session, user_id: int, ip: str | None, user_agent: str | None) -> UserSession:
    limit = get_settings(db)["max_devices"]
    if limit > 0:
        others = active_sessions(db, user_id)
        for old in others[: max(0, len(others) - limit + 1)]:
            revoke(old, "new_login")
    session = UserSession(user_id=user_id, ip_address=ip, user_agent=user_agent)
    db.add(session)
    db.commit()
    db.refresh(session)
    return session


def touch(session: UserSession, db: Session) -> None:
    now = datetime.now(timezone.utc)
    if _as_utc(session.last_seen_at) < now - TOUCH_INTERVAL:
        session.last_seen_at = now
        db.commit()


def session_is_active(db: Session, user_id: int, session_id: int) -> bool:
    session = db.get(UserSession, session_id)
    return session is not None and session.user_id == user_id and is_alive(session)


def describe_device(user_agent: str | None) -> str:
    ua = user_agent or ""
    os_name = next((name for token, name in OS_NAMES if token in ua), "Không rõ hệ điều hành")
    browser = next((name for token, name in BROWSER_NAMES if token in ua), "Trình duyệt khác")
    return f"{browser} trên {os_name}"

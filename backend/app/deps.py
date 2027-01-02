import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, UserSession
from app.security import decode_token
from app.session_service import REVOKE_MESSAGES, touch

bearer = HTTPBearer(auto_error=False)
UNAUTHORIZED_MESSAGE = "Chưa đăng nhập hoặc phiên đã hết hạn"


def get_current_session(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    db: Session = Depends(get_db),
) -> UserSession:
    unauthorized = HTTPException(status.HTTP_401_UNAUTHORIZED, UNAUTHORIZED_MESSAGE)
    if credentials is None:
        raise unauthorized
    try:
        user_id, session_id = decode_token(credentials.credentials)
    except (jwt.PyJWTError, KeyError, TypeError, ValueError):
        raise unauthorized
    session = db.get(UserSession, session_id)
    if session is None or session.user_id != user_id:
        raise unauthorized
    if session.revoked_at is not None:
        message = REVOKE_MESSAGES.get(session.revoke_reason or "", "Phiên này đã bị đăng xuất.")
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, message)
    touch(session, db)
    return session


def get_current_user(
    session: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> User:
    user = db.get(User, session.user_id)
    if user is None or not user.is_active or user.approval_status != "approved":
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, UNAUTHORIZED_MESSAGE)
    return user


def get_admin_user(user: User = Depends(get_current_user)) -> User:
    if not user.is_admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Chỉ quản trị viên mới thực hiện được thao tác này")
    return user

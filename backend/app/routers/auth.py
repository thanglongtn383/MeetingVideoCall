from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_current_session, get_current_user
from app.models import LoginLog, OrgUnit, User, UserSession
from app.org import all_units
from app.ratelimit import login_limiter
from app.realtime import hub
from app.schemas import (
    AuthOptionsOut,
    ChangePasswordIn,
    DeviceSessionOut,
    LoginIn,
    LoginLogOut,
    PublicUnitOut,
    RegisterIn,
    RegisterOut,
    TokenOut,
    UserMeOut,
)
from app.security import create_access_token, hash_password, verify_password
from app.serializers import as_utc, me_out
from app.session_service import active_sessions, describe_device, is_alive, open_session, revoke
from app.settings_service import get_settings

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _token_response(user: User, session_id: int) -> TokenOut:
    return TokenOut(access_token=create_access_token(user.id, session_id), user=me_out(user))


def _client_info(request: Request) -> tuple[str | None, str]:
    ip = request.client.host if request.client else None
    user_agent = (request.headers.get("user-agent") or "")[:300]
    return ip, user_agent


def _log_login(db: Session, username: str, user_id: int | None, success: bool, reason: str | None, request: Request) -> None:
    ip, user_agent = _client_info(request)
    db.add(
        LoginLog(
            username=username[:50],
            user_id=user_id,
            success=success,
            reason=reason,
            ip_address=ip,
            user_agent=user_agent,
        )
    )
    db.commit()


@router.get("/options", response_model=AuthOptionsOut)
def auth_options(db: Session = Depends(get_db)):
    current = get_settings(db)
    return AuthOptionsOut(
        allow_self_register=current["allow_self_register"],
        require_registration_approval=current["require_registration_approval"],
        company_name=current["company_name"],
        recording_enabled=current["recording_enabled"],
        recording_retention_days=current["recording_retention_days"],
    )


@router.get("/units", response_model=list[PublicUnitOut])
def public_units(db: Session = Depends(get_db)):
    units = sorted(all_units(db).values(), key=lambda u: u.name.lower())
    return [PublicUnitOut(id=u.id, name=u.name, kind=u.kind, parent_id=u.parent_id) for u in units]


@router.post("/register", response_model=RegisterOut, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterIn,
    request: Request,
    background: BackgroundTasks,
    db: Session = Depends(get_db),
):
    current = get_settings(db)
    if not current["allow_self_register"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Đăng ký tài khoản đã bị tắt. Vui lòng liên hệ quản trị viên.")
    unit = db.get(OrgUnit, payload.unit_id)
    if unit is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Phòng ban không hợp lệ")

    needs_approval = current["require_registration_approval"]
    user = User(
        username=payload.username.lower(),
        display_name=payload.display_name.strip(),
        password_hash=hash_password(payload.password),
        phone=payload.phone,
        unit_id=unit.id,
        approval_status="pending" if needs_approval else "approved",
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Tên đăng nhập đã tồn tại")
    db.refresh(user)

    if needs_approval:
        admin_ids = db.scalars(select(User.id).where(User.is_admin == True, User.is_active == True)).all()
        for admin_id in admin_ids:
            background.add_task(
                hub.send_to_user,
                admin_id,
                {"type": "registration_pending", "data": {"username": user.username, "display_name": user.display_name}},
            )
        return RegisterOut(
            status="pending",
            message="Đăng ký thành công. Tài khoản sẽ được kích hoạt sau khi quản trị viên phê duyệt.",
        )
    session = open_session(db, user.id, *_client_info(request))
    token = _token_response(user, session.id)
    return RegisterOut(
        status="active",
        message="Đăng ký thành công.",
        access_token=token.access_token,
        user=token.user,
    )


@router.post("/login", response_model=TokenOut)
def login(payload: LoginIn, request: Request, db: Session = Depends(get_db)):
    key = payload.username.strip().lower()
    current = get_settings(db)
    max_failures = current["login_max_failures"]
    window = current["login_lock_minutes"] * 60

    retry = login_limiter.retry_after(key, max_failures, window)
    if retry is not None:
        _log_login(db, key, None, False, "Bị khóa tạm thời do đăng nhập sai nhiều lần", request)
        minutes = max(1, -(-retry // 60))
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS,
            f"Đăng nhập sai quá nhiều lần. Thử lại sau khoảng {minutes} phút.",
        )

    user = db.scalar(select(User).where(User.username == key))
    if user is None or not verify_password(payload.password, user.password_hash):
        login_limiter.record_failure(key)
        _log_login(db, key, user.id if user else None, False, "Sai tên đăng nhập hoặc mật khẩu", request)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sai tên đăng nhập hoặc mật khẩu")

    if user.approval_status == "rejected":
        _log_login(db, key, user.id, False, "Đăng ký đã bị từ chối", request)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Đăng ký tài khoản này đã bị từ chối")
    if user.approval_status == "pending":
        _log_login(db, key, user.id, False, "Tài khoản chưa được phê duyệt", request)
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Tài khoản đang chờ quản trị viên phê duyệt")
    if not user.is_active:
        login_limiter.record_failure(key)
        _log_login(db, key, user.id, False, "Tài khoản đã bị khóa", request)
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sai tên đăng nhập hoặc mật khẩu")

    login_limiter.reset(key)
    _log_login(db, key, user.id, True, None, request)
    session = open_session(db, user.id, *_client_info(request))
    return _token_response(user, session.id)


@router.get("/me", response_model=UserMeOut)
def me(user: User = Depends(get_current_user)):
    return me_out(user)


@router.get("/login-logs", response_model=list[LoginLogOut])
def my_login_logs(
    limit: int = Query(50, ge=1, le=200),
    db: Session = Depends(get_db),
    user: User = Depends(get_current_user),
):
    return list(
        db.scalars(
            select(LoginLog)
            .where(LoginLog.user_id == user.id)
            .order_by(LoginLog.created_at.desc(), LoginLog.id.desc())
            .limit(limit)
        ).all()
    )


@router.post("/change-password", status_code=status.HTTP_204_NO_CONTENT)
def change_password(
    payload: ChangePasswordIn,
    user: User = Depends(get_current_user),
    current: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    if not verify_password(payload.current_password, user.password_hash):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Mật khẩu hiện tại không đúng")
    user.password_hash = hash_password(payload.new_password)
    for other in active_sessions(db, user.id):
        if other.id != current.id:
            revoke(other, "password")
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/sessions", response_model=list[DeviceSessionOut])
def my_sessions(
    user: User = Depends(get_current_user),
    current: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    return [
        DeviceSessionOut(
            id=row.id,
            device=describe_device(row.user_agent),
            ip_address=row.ip_address,
            created_at=as_utc(row.created_at),
            last_seen_at=as_utc(row.last_seen_at),
            current=row.id == current.id,
        )
        for row in active_sessions(db, user.id)
    ]


@router.delete("/sessions/{session_id}", status_code=status.HTTP_204_NO_CONTENT)
def revoke_my_session(
    session_id: int,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = db.get(UserSession, session_id)
    if row is None or row.user_id != user.id or not is_alive(row):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy thiết bị đăng nhập")
    revoke(row, "user")
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
def logout(
    current: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
):
    revoke(current, "user")
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)

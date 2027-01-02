from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, joinedload

from app.database import get_db
from app.deps import get_admin_user
from app.models import LoginLog, Meeting, MeetingParticipant, OrgUnit, User
from app.org import all_units, build_tree, descendant_ids, member_counts
from app.schemas import (
    AdminUserCreateIn,
    AdminUserOut,
    AdminUserUpdateIn,
    CallLogOut,
    CallParticipantOut,
    LoginLogOut,
    OrgUnitIn,
    OrgUnitOut,
    OrgUnitPatch,
    SettingsIn,
    SettingsOut,
)
from app.recording_service import purge_expired_recordings
from app.security import hash_password
from app.serializers import admin_user_out
from app.session_service import active_sessions, revoke
from app.settings_service import get_settings, update_settings

router = APIRouter(prefix="/api/admin", tags=["admin"])


def _require_unit(db: Session, unit_id: int) -> OrgUnit:
    unit = db.get(OrgUnit, unit_id)
    if unit is None:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Phòng ban hoặc cơ quan không tồn tại")
    return unit


def _load_user(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Không tìm thấy người dùng")
    return user


@router.get("/users", response_model=list[AdminUserOut])
def list_users(admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    users = db.scalars(select(User).options(joinedload(User.unit)).order_by(User.username)).all()
    return [admin_user_out(u) for u in users]


@router.post("/users", response_model=AdminUserOut, status_code=status.HTTP_201_CREATED)
def create_user(payload: AdminUserCreateIn, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    _require_unit(db, payload.unit_id)
    user = User(
        username=payload.username.lower(),
        display_name=payload.display_name.strip(),
        password_hash=hash_password(payload.password),
        phone=payload.phone,
        unit_id=payload.unit_id,
        is_admin=payload.is_admin,
        is_unit_head=payload.is_unit_head,
        approval_status="approved",
    )
    db.add(user)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status.HTTP_409_CONFLICT, "Tên đăng nhập đã tồn tại")
    db.refresh(user)
    return admin_user_out(user)


@router.patch("/users/{user_id}", response_model=AdminUserOut)
def update_user(
    user_id: int,
    payload: AdminUserUpdateIn,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    user = _load_user(db, user_id)
    fields = payload.model_fields_set
    if user.id == admin.id and (payload.is_active is False or payload.is_admin is False):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không thể tự khóa hoặc tự gỡ quyền quản trị của mình")
    if "unit_id" in fields:
        if payload.unit_id is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Phải chọn phòng ban hoặc cơ quan")
        _require_unit(db, payload.unit_id)
        user.unit_id = payload.unit_id
    if payload.display_name is not None:
        user.display_name = payload.display_name.strip()
    if payload.phone is not None:
        user.phone = payload.phone
    if payload.is_active is not None:
        user.is_active = payload.is_active
    if payload.is_admin is not None:
        user.is_admin = payload.is_admin
    if payload.is_unit_head is not None:
        if payload.is_unit_head and user.unit_id is None:
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Cần gán phòng ban trước khi đặt làm trưởng phòng")
        user.is_unit_head = payload.is_unit_head
    if payload.password is not None:
        user.password_hash = hash_password(payload.password)
    db.commit()
    db.refresh(user)
    return admin_user_out(user)


@router.get("/registrations", response_model=list[AdminUserOut])
def list_registrations(admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    users = db.scalars(
        select(User)
        .options(joinedload(User.unit))
        .where(User.approval_status == "pending")
        .order_by(User.created_at)
    ).all()
    return [admin_user_out(u) for u in users]


@router.post("/users/{user_id}/approve", response_model=AdminUserOut)
def approve_user(user_id: int, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    user = _load_user(db, user_id)
    user.approval_status = "approved"
    user.is_active = True
    db.commit()
    db.refresh(user)
    return admin_user_out(user)


@router.post("/users/{user_id}/reject", response_model=AdminUserOut)
def reject_user(user_id: int, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    user = _load_user(db, user_id)
    if user.id == admin.id:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không thể tự từ chối chính mình")
    user.approval_status = "rejected"
    user.is_active = False
    db.commit()
    db.refresh(user)
    return admin_user_out(user)


@router.post("/users/{user_id}/revoke-sessions", status_code=status.HTTP_204_NO_CONTENT)
def revoke_user_sessions(user_id: int, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    user = _load_user(db, user_id)
    for row in active_sessions(db, user.id):
        revoke(row, "admin")
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/settings", response_model=SettingsOut)
def read_settings(admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    return SettingsOut(**get_settings(db))


@router.put("/settings", response_model=SettingsOut)
def write_settings(payload: SettingsIn, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    changes = payload.model_dump(exclude_unset=True)
    return SettingsOut(**update_settings(db, changes))


@router.post("/recordings/purge")
def purge_recordings(admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    return {"deleted": purge_expired_recordings(db)}


@router.get("/org", response_model=list[OrgUnitOut])
def list_org_units(admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    units = all_units(db)
    counts = member_counts(db)
    return [
        OrgUnitOut(
            id=u.id,
            name=u.name,
            kind=u.kind,
            parent_id=u.parent_id,
            member_count=counts.get(u.id, 0),
        )
        for u in sorted(units.values(), key=lambda x: x.name.lower())
    ]


@router.post("/org", response_model=OrgUnitOut, status_code=status.HTTP_201_CREATED)
def create_org_unit(payload: OrgUnitIn, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    if payload.parent_id is not None:
        _require_unit(db, payload.parent_id)
    unit = OrgUnit(name=payload.name.strip(), kind=payload.kind, parent_id=payload.parent_id)
    db.add(unit)
    db.commit()
    db.refresh(unit)
    return OrgUnitOut(id=unit.id, name=unit.name, kind=unit.kind, parent_id=unit.parent_id, member_count=0)


@router.patch("/org/{unit_id}", response_model=OrgUnitOut)
def update_org_unit(
    unit_id: int,
    payload: OrgUnitPatch,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    unit = _require_unit(db, unit_id)
    units = all_units(db)
    if "parent_id" in payload.model_fields_set and payload.parent_id is not None:
        if payload.parent_id in descendant_ids(units, unit.id):
            raise HTTPException(status.HTTP_400_BAD_REQUEST, "Không thể chuyển đơn vị vào chính đơn vị con của nó")
        _require_unit(db, payload.parent_id)
        unit.parent_id = payload.parent_id
    elif "parent_id" in payload.model_fields_set:
        unit.parent_id = None
    if payload.name is not None:
        unit.name = payload.name.strip()
    if payload.kind is not None:
        unit.kind = payload.kind
    db.commit()
    db.refresh(unit)
    counts = member_counts(db)
    return OrgUnitOut(
        id=unit.id,
        name=unit.name,
        kind=unit.kind,
        parent_id=unit.parent_id,
        member_count=counts.get(unit.id, 0),
    )


@router.delete("/org/{unit_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_org_unit(unit_id: int, admin: User = Depends(get_admin_user), db: Session = Depends(get_db)):
    unit = _require_unit(db, unit_id)
    has_children = db.scalar(select(OrgUnit.id).where(OrgUnit.parent_id == unit.id))
    if has_children is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Hãy xóa hoặc chuyển các đơn vị con trước")
    has_members = db.scalar(select(User.id).where(User.unit_id == unit.id))
    if has_members is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "Còn thành viên trong đơn vị này")
    db.delete(unit)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/login-logs", response_model=list[LoginLogOut])
def list_login_logs(
    limit: int = Query(default=100, ge=1, le=500),
    username: str | None = Query(default=None, max_length=50),
    success: bool | None = None,
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    query = select(LoginLog)
    if username:
        query = query.where(LoginLog.username.contains(username.lower(), autoescape=True))
    if success is not None:
        query = query.where(LoginLog.success == success)
    rows = db.scalars(query.order_by(LoginLog.created_at.desc(), LoginLog.id.desc()).limit(limit)).all()
    return [LoginLogOut.model_validate(r) for r in rows]


def _parse_datetime(value: str) -> datetime:
    return datetime.fromisoformat(value)


@router.get("/calls", response_model=list[CallLogOut])
def list_call_logs(
    limit: int = Query(default=100, ge=1, le=500),
    q: str | None = Query(default=None, max_length=100),
    date_from: str | None = Query(default=None, max_length=10),
    date_to: str | None = Query(default=None, max_length=10),
    admin: User = Depends(get_admin_user),
    db: Session = Depends(get_db),
):
    query = select(Meeting).options(joinedload(Meeting.host))
    if q:
        query = query.where(
            or_(
                Meeting.title.contains(q, autoescape=True),
                Meeting.code == q.strip(),
                Meeting.host_id.in_(select(User.id).where(User.display_name.contains(q, autoescape=True))),
            )
        )
    if date_from:
        query = query.where(Meeting.created_at >= _parse_datetime(date_from))
    if date_to:
        query = query.where(Meeting.created_at <= _parse_datetime(date_to + "T23:59:59"))
    meetings = db.scalars(query.order_by(Meeting.created_at.desc()).limit(limit)).all()

    ids = [m.id for m in meetings]
    participants_by_meeting: dict[int, list[CallParticipantOut]] = {}
    if ids:
        rows = db.scalars(
            select(MeetingParticipant)
            .options(joinedload(MeetingParticipant.user))
            .where(MeetingParticipant.meeting_id.in_(ids))
            .order_by(MeetingParticipant.joined_at)
        ).all()
        for row in rows:
            participants_by_meeting.setdefault(row.meeting_id, []).append(
                CallParticipantOut(
                    user_id=row.user_id,
                    name=row.user.display_name,
                    joined_at=row.joined_at,
                    left_at=row.left_at,
                )
            )

    return [
        CallLogOut(
            id=m.id,
            code=m.code,
            title=m.title,
            is_direct=m.is_direct,
            is_active=m.is_active,
            host_name=m.host.display_name,
            created_at=m.created_at,
            ended_at=m.ended_at,
            participants=participants_by_meeting.get(m.id, []),
        )
        for m in meetings
    ]

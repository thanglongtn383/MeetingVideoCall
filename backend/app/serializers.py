from datetime import datetime, timezone

from app.models import JoinRequest, Meeting, Recording, User
from app.schemas import (
    AdminUserOut,
    JoinRequestOut,
    MeetingOut,
    RecordingOut,
    UnitBrief,
    UserMeOut,
    UserOut,
)


def as_utc(value: datetime | None) -> datetime | None:
    if value is None:
        return None
    return value if value.tzinfo else value.replace(tzinfo=timezone.utc)


def me_out(user: User) -> UserMeOut:
    return UserMeOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        is_admin=user.is_admin,
        is_unit_head=user.is_unit_head,
        phone=user.phone,
        unit=UnitBrief(id=user.unit.id, name=user.unit.name) if user.unit else None,
    )


def admin_user_out(user: User) -> AdminUserOut:
    return AdminUserOut(
        id=user.id,
        username=user.username,
        display_name=user.display_name,
        phone=user.phone,
        unit_id=user.unit_id,
        unit_name=user.unit.name if user.unit else None,
        is_active=user.is_active,
        is_admin=user.is_admin,
        is_unit_head=user.is_unit_head,
        approval_status=user.approval_status,
        created_at=user.created_at,
    )


def meeting_out(meeting: Meeting) -> MeetingOut:
    return MeetingOut(
        id=meeting.id,
        code=meeting.code,
        title=meeting.title,
        host=UserOut.model_validate(meeting.host),
        scheduled_start=as_utc(meeting.scheduled_start),
        is_direct=meeting.is_direct,
        is_active=meeting.is_active,
        created_at=as_utc(meeting.created_at),
        started_at=as_utc(meeting.started_at),
        ended_at=as_utc(meeting.ended_at),
        invitees=[UserOut.model_validate(invite.user) for invite in meeting.invites],
    )


def recording_out(recording: Recording) -> RecordingOut:
    return RecordingOut(
        id=recording.id,
        kind=recording.kind,
        meeting_id=recording.meeting_id,
        meeting_code=recording.meeting.code if recording.meeting else None,
        title=recording.title,
        file_name=recording.file_name,
        status=recording.status,
        started_by_name=recording.starter.display_name,
        started_at=as_utc(recording.started_at),
        ended_at=as_utc(recording.ended_at),
        size_bytes=recording.size_bytes or 0,
        duration_seconds=recording.duration_seconds or 0,
    )


def join_request_out(request: JoinRequest) -> JoinRequestOut:
    return JoinRequestOut(
        id=request.id,
        status=request.status,
        meeting_code=request.meeting.code,
        meeting_title=request.meeting.title,
        requester=UserOut.model_validate(request.requester),
        created_at=request.created_at,
    )

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


PHONE_PATTERN = r"^\+?[0-9]{9,15}$"
USERNAME_PATTERN = r"^[A-Za-z0-9_.]+$"


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str


class UnitBrief(BaseModel):
    id: int
    name: str


class UserMeOut(UserOut):
    is_admin: bool
    is_unit_head: bool
    phone: str | None = None
    unit: UnitBrief | None = None


class AuthOptionsOut(BaseModel):
    allow_self_register: bool
    require_registration_approval: bool
    company_name: str
    recording_enabled: bool
    recording_retention_days: int


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=USERNAME_PATTERN)
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=64)
    phone: str = Field(min_length=9, max_length=16, pattern=PHONE_PATTERN)
    unit_id: int = Field(gt=0)


class RegisterOut(BaseModel):
    status: Literal["active", "pending"]
    message: str
    access_token: str | None = None
    token_type: str = "bearer"
    user: UserMeOut | None = None


class LoginIn(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=64)


class ChangePasswordIn(BaseModel):
    current_password: str = Field(min_length=1, max_length=64)
    new_password: str = Field(min_length=8, max_length=64)


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserMeOut


class UserSearchOut(UserOut):
    relation: str
    friendship_id: int | None = None


class OrgNodeOut(BaseModel):
    id: int
    name: str
    kind: str
    member_count: int
    children: list["OrgNodeOut"] = []


class OrgMemberOut(BaseModel):
    id: int
    username: str
    display_name: str
    phone: str | None = None
    unit_id: int | None = None
    unit_name: str | None = None
    is_unit_head: bool
    relation: str
    friendship_id: int | None = None


class OrgUnitIn(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    kind: Literal["org", "dept"] = "dept"
    parent_id: int | None = None


class OrgUnitPatch(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    kind: Literal["org", "dept"] | None = None
    parent_id: int | None = None


class PublicUnitOut(BaseModel):
    id: int
    name: str
    kind: str
    parent_id: int | None


class OrgUnitOut(BaseModel):
    id: int
    name: str
    kind: str
    parent_id: int | None
    member_count: int


class FriendRequestIn(BaseModel):
    username: str = Field(min_length=3, max_length=50)


class FriendBulkIn(BaseModel):
    user_ids: list[int] = Field(min_length=1, max_length=200)


class SkippedOut(BaseModel):
    user_id: int
    reason: str


class FriendBulkOut(BaseModel):
    sent: list[int]
    skipped: list[SkippedOut]


class FriendshipOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    status: str
    requester: UserOut
    addressee: UserOut


class FriendOut(UserOut):
    friendship_id: int


class FriendsOut(BaseModel):
    friends: list[FriendOut]
    incoming: list[FriendshipOut]
    outgoing: list[FriendshipOut]


class MeetingCreateIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    scheduled_start: datetime | None = None
    invitee_ids: list[int] = Field(default_factory=list, max_length=500)


class MeetingOut(BaseModel):
    id: int
    code: str
    title: str
    host: UserOut
    scheduled_start: datetime | None
    is_direct: bool
    is_active: bool
    created_at: datetime
    started_at: datetime | None = None
    ended_at: datetime | None = None
    invitees: list[UserOut]


class MeetingControlsIn(BaseModel):
    lock_mic: bool | None = None
    lock_camera: bool | None = None
    lock_screen: bool | None = None
    lock_chat: bool | None = None


class MeetingControlsOut(BaseModel):
    lock_mic: bool
    lock_camera: bool
    lock_screen: bool
    lock_chat: bool


class ParticipantControlIn(BaseModel):
    action: Literal[
        "mute_mic",
        "mute_camera",
        "mute_screen",
        "block_mic",
        "allow_mic",
        "block_camera",
        "allow_camera",
        "block_screen",
        "allow_screen",
    ]


class MeetingJoinOut(BaseModel):
    token: str
    server_url: str
    room: str
    is_host: bool
    meeting: MeetingOut
    controls: MeetingControlsOut


class AccessCheckOut(BaseModel):
    status: Literal["allowed", "pending", "denied"]
    request_id: int | None = None
    meeting_code: str


class JoinRequestOut(BaseModel):
    id: int
    status: str
    meeting_code: str
    meeting_title: str
    requester: UserOut
    created_at: datetime


class RecordingOut(BaseModel):
    id: int
    kind: str
    meeting_id: int | None
    meeting_code: str | None
    title: str
    file_name: str
    status: str
    started_by_name: str
    started_at: datetime
    ended_at: datetime | None
    size_bytes: int
    duration_seconds: int


class ScreenRecordingIn(BaseModel):
    title: str = Field(default="", max_length=200)


class RecordingStartOut(BaseModel):
    id: int
    status: str


class RecordingChunkOut(BaseModel):
    size_bytes: int


class RecordingStopIn(BaseModel):
    duration_seconds: int = Field(ge=0, le=86400)


class ChatMessageIn(BaseModel):
    text: str = Field(min_length=1, max_length=1000)


class ChatMessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    sender_id: int
    sender_name: str
    text: str
    created_at: datetime


class AdminUserOut(BaseModel):
    id: int
    username: str
    display_name: str
    phone: str | None
    unit_id: int | None
    unit_name: str | None
    is_active: bool
    is_admin: bool
    is_unit_head: bool
    approval_status: str
    created_at: datetime


class AdminUserCreateIn(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=USERNAME_PATTERN)
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=64)
    phone: str = Field(min_length=9, max_length=16, pattern=PHONE_PATTERN)
    unit_id: int = Field(gt=0)
    is_admin: bool = False
    is_unit_head: bool = False


class AdminUserUpdateIn(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    phone: str | None = Field(default=None, min_length=9, max_length=16, pattern=PHONE_PATTERN)
    unit_id: int | None = None
    is_active: bool | None = None
    is_admin: bool | None = None
    is_unit_head: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=64)


class SettingsOut(BaseModel):
    company_name: str
    allow_self_register: bool
    require_registration_approval: bool
    login_max_failures: int
    login_lock_minutes: int
    recording_enabled: bool
    recording_retention_days: int
    max_devices: int
    reminder_minutes: int


class SettingsIn(BaseModel):
    company_name: str | None = Field(default=None, min_length=1, max_length=100)
    allow_self_register: bool | None = None
    require_registration_approval: bool | None = None
    login_max_failures: int | None = Field(default=None, ge=1, le=50)
    login_lock_minutes: int | None = Field(default=None, ge=1, le=1440)
    recording_enabled: bool | None = None
    recording_retention_days: int | None = Field(default=None, ge=0, le=3650)
    max_devices: int | None = Field(default=None, ge=0, le=20)
    reminder_minutes: int | None = Field(default=None, ge=0, le=1440)


class DeviceSessionOut(BaseModel):
    id: int
    device: str
    ip_address: str | None
    created_at: datetime
    last_seen_at: datetime
    current: bool


class LoginLogOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    user_id: int | None
    success: bool
    reason: str | None
    ip_address: str | None
    user_agent: str | None
    created_at: datetime


class CallParticipantOut(BaseModel):
    user_id: int
    name: str
    joined_at: datetime
    left_at: datetime | None


class CallLogOut(BaseModel):
    id: int
    code: str
    title: str
    is_direct: bool
    is_active: bool
    host_name: str
    created_at: datetime
    ended_at: datetime | None
    participants: list[CallParticipantOut]


class MeetingNoteIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


class MeetingNoteOut(BaseModel):
    id: int
    author_id: int
    author_name: str
    text: str
    created_at: datetime


class MinuteActionIn(BaseModel):
    task: str = Field(min_length=1, max_length=500)
    owner: str = Field(default="", max_length=100)
    due_date: str = Field(default="", max_length=10)
    done: bool = False


class MinuteActionOut(MinuteActionIn):
    id: int


class MinutesIn(BaseModel):
    summary: str = Field(default="", max_length=4000)
    discussion: str = Field(default="", max_length=8000)
    decisions: str = Field(default="", max_length=4000)
    actions: list[MinuteActionIn] = Field(default_factory=list, max_length=100)


class MinutesOut(MinutesIn):
    actions: list[MinuteActionOut] = Field(default_factory=list)
    meeting_code: str
    meeting_title: str
    updated_by_name: str | None = None
    updated_at: datetime | None = None
    can_edit: bool


class SeriesIn(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    weekdays: list[int] = Field(min_length=1, max_length=7)
    start_time: str = Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")
    start_date: date
    end_date: date | None = None
    invitee_ids: list[int] = Field(default_factory=list, max_length=500)


class SeriesOut(BaseModel):
    id: int
    title: str
    weekdays: list[int]
    start_time: str
    start_date: date
    end_date: date | None
    is_active: bool
    host: UserOut
    invitees: list[UserOut]
    next_meeting_code: str | None = None
    next_start: datetime | None = None

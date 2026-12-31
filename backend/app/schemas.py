from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str


class UserMeOut(UserOut):
    is_admin: bool


class AuthOptionsOut(BaseModel):
    allow_self_register: bool


class RegisterIn(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.]+$")
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=64)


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


class FriendRequestIn(BaseModel):
    username: str = Field(min_length=3, max_length=50)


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
    invitees: list[UserOut]


class MeetingJoinOut(BaseModel):
    token: str
    server_url: str
    room: str
    is_host: bool
    meeting: MeetingOut


class RecordingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    egress_id: str
    file_name: str
    status: str
    created_at: datetime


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
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    display_name: str
    is_active: bool
    is_admin: bool
    created_at: datetime


class AdminUserCreateIn(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9_.]+$")
    display_name: str = Field(min_length=1, max_length=100)
    password: str = Field(min_length=8, max_length=64)
    is_admin: bool = False


class AdminUserUpdateIn(BaseModel):
    display_name: str | None = Field(default=None, min_length=1, max_length=100)
    is_active: bool | None = None
    is_admin: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=64)

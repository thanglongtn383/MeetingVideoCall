import logging
from datetime import timedelta

from livekit import api

from app.config import settings

logger = logging.getLogger("meethub.livekit")


def build_join_token(identity: str, name: str, room: str, is_admin: bool = False) -> str:
    grants = api.VideoGrants(
        room_join=True,
        room=room,
        can_publish=True,
        can_subscribe=True,
        can_publish_data=True,
        room_admin=is_admin,
    )
    return (
        api.AccessToken(settings.livekit_api_key, settings.livekit_api_secret)
        .with_identity(identity)
        .with_name(name)
        .with_ttl(timedelta(hours=4))
        .with_grants(grants)
        .to_jwt()
    )


def _client() -> api.LiveKitAPI:
    return api.LiveKitAPI(settings.livekit_api_url, settings.livekit_api_key, settings.livekit_api_secret)


async def delete_room(room: str) -> None:
    try:
        async with _client() as lkapi:
            await lkapi.room.delete_room(api.DeleteRoomRequest(room=room))
    except Exception:
        logger.exception("Không xóa được phòng LiveKit %s", room)


async def remove_participant(room: str, identity: str) -> None:
    async with _client() as lkapi:
        await lkapi.room.remove_participant(api.RoomParticipantIdentity(room=room, identity=identity))


async def list_identities(room: str) -> set[str] | None:
    try:
        async with _client() as lkapi:
            response = await lkapi.room.list_participants(api.ListParticipantsRequest(room=room))
        return {participant.identity for participant in response.participants}
    except Exception:
        logger.exception("Không lấy được danh sách người tham gia phòng LiveKit %s", room)
        return None


def user_identity_prefix(user_id: int) -> str:
    return f"{user_id}-"


async def user_is_connected(room: str, user_id: int, cache: dict[str, set[str] | None] | None = None) -> bool:
    if cache is None:
        cache = {}
    if room not in cache:
        cache[room] = await list_identities(room)
    identities = cache[room]
    if identities is None:
        return True
    prefix = user_identity_prefix(user_id)
    return any(identity.startswith(prefix) for identity in identities)


async def disconnect_user(room: str, user_id: int) -> None:
    identities = await list_identities(room)
    if not identities:
        return
    prefix = user_identity_prefix(user_id)
    for identity in identities:
        if identity.startswith(prefix):
            try:
                await remove_participant(room, identity)
            except Exception:
                logger.exception("Không đưa được %s ra khỏi phòng %s", identity, room)

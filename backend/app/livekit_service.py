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

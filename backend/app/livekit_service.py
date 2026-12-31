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
        room_record=is_admin,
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


async def start_recording(room: str, file_name: str) -> str:
    request = api.RoomCompositeEgressRequest(
        room_name=room,
        layout="speaker",
        audio_only=False,
        file_outputs=[
            api.EncodedFileOutput(
                file_type=api.EncodedFileType.MP4,
                filepath=f"{settings.recordings_path}/{file_name}",
            )
        ],
    )
    async with _client() as lkapi:
        info = await lkapi.egress.start_room_composite_egress(request)
    return info.egress_id


async def stop_recording(egress_id: str) -> None:
    async with _client() as lkapi:
        await lkapi.egress.stop_egress(api.StopEgressRequest(egress_id=egress_id))


async def delete_room(room: str) -> None:
    try:
        async with _client() as lkapi:
            await lkapi.room.delete_room(api.DeleteRoomRequest(room=room))
    except Exception:
        logger.exception("Không xóa được phòng LiveKit %s", room)


async def remove_participant(room: str, identity: str) -> None:
    async with _client() as lkapi:
        await lkapi.room.remove_participant(api.RoomParticipantIdentity(room=room, identity=identity))

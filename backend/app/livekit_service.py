import logging
from datetime import timedelta

from livekit import api
from livekit.protocol import models as proto

from app.config import settings

logger = logging.getLogger("meethub.livekit")

CONTROL_KINDS = ("mic", "camera", "screen")
KIND_SOURCES = {
    "mic": ["microphone"],
    "camera": ["camera"],
    "screen": ["screen_share", "screen_share_audio"],
}
SOURCE_ENUMS = {
    "microphone": proto.TrackSource.MICROPHONE,
    "camera": proto.TrackSource.CAMERA,
    "screen_share": proto.TrackSource.SCREEN_SHARE,
    "screen_share_audio": proto.TrackSource.SCREEN_SHARE_AUDIO,
}
ENUM_TO_KIND = {
    proto.TrackSource.MICROPHONE: "mic",
    proto.TrackSource.CAMERA: "camera",
    proto.TrackSource.SCREEN_SHARE: "screen",
    proto.TrackSource.SCREEN_SHARE_AUDIO: "screen",
}


def allowed_sources(locked: set[str], blocked: set[str]) -> list[str]:
    names: list[str] = []
    for kind in CONTROL_KINDS:
        if kind not in locked and kind not in blocked:
            names.extend(KIND_SOURCES[kind])
    return names


def build_join_token(
    identity: str,
    name: str,
    room: str,
    is_admin: bool = False,
    sources: list[str] | None = None,
) -> str:
    grants = api.VideoGrants(
        room_join=True,
        room=room,
        can_publish=sources is None or len(sources) > 0,
        can_subscribe=True,
        can_publish_data=True,
        can_publish_sources=sources,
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


async def list_participant_infos(room: str) -> list | None:
    try:
        async with _client() as lkapi:
            response = await lkapi.room.list_participants(api.ListParticipantsRequest(room=room))
        return list(response.participants)
    except Exception:
        logger.exception("Không lấy được danh sách người tham gia phòng LiveKit %s", room)
        return None


async def list_identities(room: str) -> set[str] | None:
    infos = await list_participant_infos(room)
    if infos is None:
        return None
    return {participant.identity for participant in infos}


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


async def enforce_user(room: str, user_id: int, sources: list[str], mute_kinds: set[str] | None = None) -> None:
    infos = await list_participant_infos(room)
    if infos is None:
        return
    prefix = user_identity_prefix(user_id)
    allowed = {SOURCE_ENUMS[name] for name in sources}
    muted_enums = {SOURCE_ENUMS[name] for kind in (mute_kinds or set()) for name in KIND_SOURCES[kind]}
    try:
        async with _client() as lkapi:
            for info in infos:
                if not info.identity.startswith(prefix):
                    continue
                permission = proto.ParticipantPermission(
                    can_subscribe=True,
                    can_publish=len(sources) > 0,
                    can_publish_data=True,
                    can_publish_sources=[SOURCE_ENUMS[name] for name in sources],
                )
                await lkapi.room.update_participant(
                    api.UpdateParticipantRequest(room=room, identity=info.identity, permission=permission)
                )
                for track in info.tracks:
                    if track.source not in ENUM_TO_KIND:
                        continue
                    should_mute = track.source not in allowed or track.source in muted_enums
                    if should_mute and not track.muted:
                        await lkapi.room.mute_published_track(
                            api.MuteRoomTrackRequest(room=room, identity=info.identity, track_sid=track.sid, muted=True)
                        )
    except Exception:
        logger.exception("Không áp dụng được quyền cho người dùng %s trong phòng %s", user_id, room)

import asyncio
from types import SimpleNamespace

import jwt

from app import livekit_service
from app.config import settings


def decode_grants(token: str) -> dict:
    claims = jwt.decode(token, settings.livekit_api_secret, algorithms=["HS256"], options={"verify_aud": False})
    return claims["video"]


def test_unrestricted_token_allows_publishing_everything():
    grants = decode_grants(livekit_service.build_join_token("1-abc", "Host", "room-1", sources=None))

    assert grants["canPublish"] is True
    assert "canPublishSources" not in grants


def test_restricted_token_lists_only_allowed_sources():
    grants = decode_grants(
        livekit_service.build_join_token("2-abc", "Guest", "room-1", sources=["microphone"])
    )

    assert grants["canPublish"] is True
    assert grants["canPublishSources"] == ["microphone"]


def test_token_with_no_allowed_sources_cannot_publish():
    grants = decode_grants(livekit_service.build_join_token("2-abc", "Guest", "room-1", sources=[]))

    assert grants["canPublish"] is False
    assert grants["canPublishData"] is True


def test_enforce_user_with_no_sources_disables_publishing(monkeypatch):
    requests = []

    class FakeRoomService:
        async def update_participant(self, request):
            requests.append(request)

    class FakeClient:
        room = FakeRoomService()

        async def __aenter__(self):
            return self

        async def __aexit__(self, *exc):
            return False

    async def fake_infos(room):
        return [SimpleNamespace(identity="7-abc", tracks=[])]

    monkeypatch.setattr(livekit_service, "_client", lambda: FakeClient())
    monkeypatch.setattr(livekit_service, "list_participant_infos", fake_infos)

    asyncio.run(livekit_service.enforce_user("room-1", 7, []))

    assert len(requests) == 1
    assert requests[0].permission.can_publish is False
    assert requests[0].permission.can_publish_data is True

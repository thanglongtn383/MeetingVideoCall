import pytest

from app import livekit_service
from app.routers import meetings as meetings_router


@pytest.fixture
def calls(monkeypatch):
    enforced: list[dict] = []
    issued: list[dict] = []

    async def fake_enforce(room, user_id, sources, mute_kinds=None):
        enforced.append({"room": room, "user_id": user_id, "sources": sorted(sources), "mute": set(mute_kinds or ())})

    def fake_build(**kwargs):
        issued.append(kwargs)
        return "token"

    async def no_livekit(room):
        return set()

    monkeypatch.setattr(meetings_router, "enforce_user", fake_enforce)
    monkeypatch.setattr(meetings_router, "build_join_token", fake_build)
    monkeypatch.setattr(livekit_service, "list_identities", no_livekit)
    return enforced, issued


def create_meeting(client, owner, title, invitees):
    response = client.post(
        "/api/meetings",
        json={"title": title, "invitee_ids": invitees},
        headers=owner["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


def join(client, user, code):
    response = client.post(f"/api/meetings/{code}/join", headers=user["headers"])
    assert response.status_code == 200, response.text
    return response.json()


def test_only_host_can_change_room_controls(client, make_user, calls):
    alice = make_user("alice")
    bob = make_user("bob")
    meeting = create_meeting(client, alice, "Họp kiểm soát", [bob["id"]])

    response = client.post(f"/api/meetings/{meeting['code']}/controls", json={"lock_mic": True}, headers=bob["headers"])

    assert response.status_code == 403


def test_locking_mic_updates_permissions_of_everyone_but_host(client, make_user, calls):
    enforced, _ = calls
    alice = make_user("alice")
    bob = make_user("bob")
    carol = make_user("carol")
    meeting = create_meeting(client, alice, "Họp khóa mic", [bob["id"], carol["id"]])
    join(client, alice, meeting["code"])
    join(client, bob, meeting["code"])
    join(client, carol, meeting["code"])
    enforced.clear()

    response = client.post(f"/api/meetings/{meeting['code']}/controls", json={"lock_mic": True}, headers=alice["headers"])

    assert response.status_code == 200
    assert response.json()["lock_mic"] is True
    targets = {item["user_id"] for item in enforced}
    assert targets == {bob["id"], carol["id"]}
    for item in enforced:
        assert "microphone" not in item["sources"]
        assert "camera" in item["sources"]
        assert item["mute"] == {"mic"}


def test_locked_chat_blocks_participants_but_not_host(client, make_user, calls):
    alice = make_user("alice")
    bob = make_user("bob")
    meeting = create_meeting(client, alice, "Họp khóa chat", [bob["id"]])
    join(client, alice, meeting["code"])
    join(client, bob, meeting["code"])
    assert client.post(f"/api/meetings/{meeting['code']}/controls", json={"lock_chat": True}, headers=alice["headers"]).status_code == 200

    blocked = client.post(f"/api/meetings/{meeting['code']}/messages", json={"text": "xin chào"}, headers=bob["headers"])
    allowed = client.post(f"/api/meetings/{meeting['code']}/messages", json={"text": "thông báo"}, headers=alice["headers"])

    assert blocked.status_code == 403
    assert allowed.status_code == 201


def test_host_join_gets_full_permissions_and_guest_gets_locked_ones(client, make_user, calls):
    _, issued = calls
    alice = make_user("alice")
    bob = make_user("bob")
    meeting = create_meeting(client, alice, "Họp quyền", [bob["id"]])
    assert client.post(f"/api/meetings/{meeting['code']}/controls", json={"lock_camera": True, "lock_screen": True}, headers=alice["headers"]).status_code == 200

    host_payload = join(client, alice, meeting["code"])
    guest_payload = join(client, bob, meeting["code"])

    assert host_payload["controls"]["lock_camera"] is True
    assert guest_payload["controls"]["lock_screen"] is True
    host_sources = issued[0]["sources"]
    guest_sources = issued[1]["sources"]
    assert host_sources is None
    assert guest_sources == ["microphone"]


def test_host_can_mute_and_block_one_participant(client, make_user, calls):
    enforced, _ = calls
    alice = make_user("alice")
    bob = make_user("bob")
    meeting = create_meeting(client, alice, "Họp từng người", [bob["id"]])
    join(client, alice, meeting["code"])
    join(client, bob, meeting["code"])
    identity = f"{bob['id']}-abcd"
    enforced.clear()

    muted = client.post(
        f"/api/meetings/{meeting['code']}/participants/{identity}/control",
        json={"action": "mute_camera"},
        headers=alice["headers"],
    )
    assert muted.status_code == 204
    assert enforced[-1]["mute"] == {"camera"}

    blocked = client.post(
        f"/api/meetings/{meeting['code']}/participants/{identity}/control",
        json={"action": "block_mic"},
        headers=alice["headers"],
    )
    assert blocked.status_code == 204
    assert "microphone" not in enforced[-1]["sources"]
    assert enforced[-1]["mute"] == {"mic"}

    allowed = client.post(
        f"/api/meetings/{meeting['code']}/participants/{identity}/control",
        json={"action": "allow_mic"},
        headers=alice["headers"],
    )
    assert allowed.status_code == 204
    assert "microphone" in enforced[-1]["sources"]


def test_block_survives_rejoin(client, make_user, calls):
    _, issued = calls
    alice = make_user("alice")
    bob = make_user("bob")
    meeting = create_meeting(client, alice, "Họp chặn lại", [bob["id"]])
    join(client, alice, meeting["code"])
    join(client, bob, meeting["code"])
    client.post(
        f"/api/meetings/{meeting['code']}/participants/{bob['id']}-abcd/control",
        json={"action": "block_camera"},
        headers=alice["headers"],
    )
    client.post(f"/api/meetings/{meeting['code']}/leave", headers=bob["headers"])

    join(client, bob, meeting["code"])

    assert "camera" not in issued[-1]["sources"]


def test_host_cannot_be_targeted(client, make_user, calls):
    alice = make_user("alice")
    meeting = create_meeting(client, alice, "Họp tự điều khiển", [])
    join(client, alice, meeting["code"])

    response = client.post(
        f"/api/meetings/{meeting['code']}/participants/{alice['id']}-abcd/control",
        json={"action": "mute_mic"},
        headers=alice["headers"],
    )

    assert response.status_code == 400

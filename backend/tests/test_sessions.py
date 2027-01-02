import pytest
from starlette.websockets import WebSocketDisconnect

from app import livekit_service
from tests.conftest import PASSWORD

CHROME_WINDOWS = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"


@pytest.fixture
def fake_livekit(monkeypatch):
    rooms: dict[str, set[str]] = {}
    removed: list[tuple[str, str]] = []

    async def list_identities(room):
        return set(rooms.get(room, set()))

    async def remove_participant(room, identity):
        removed.append((room, identity))
        rooms.get(room, set()).discard(identity)

    monkeypatch.setattr(livekit_service, "list_identities", list_identities)
    monkeypatch.setattr(livekit_service, "remove_participant", remove_participant)
    return rooms, removed


def login(client, username, user_agent=CHROME_WINDOWS):
    response = client.post(
        "/api/auth/login",
        json={"username": username, "password": PASSWORD},
        headers={"User-Agent": user_agent},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def whoami(client, headers):
    return client.get("/api/auth/me", headers=headers)


def create_meeting(client, owner, title):
    response = client.post("/api/meetings", json={"title": title, "invitee_ids": []}, headers=owner["headers"])
    assert response.status_code == 201, response.text
    return response.json()


def test_third_login_signs_out_the_oldest_device(client, make_user):
    make_user("alice", login=False)
    first = login(client, "alice")
    second = login(client, "alice")
    assert whoami(client, first).status_code == 200

    third = login(client, "alice")

    old = whoami(client, first)
    assert old.status_code == 401
    assert "thiết bị khác" in old.json()["detail"]
    assert whoami(client, second).status_code == 200
    assert whoami(client, third).status_code == 200


def test_zero_limit_allows_unlimited_devices(client, make_admin, make_user):
    admin = make_admin()
    changed = client.put("/api/admin/settings", json={"max_devices": 0}, headers=admin["headers"])
    assert changed.status_code == 200
    assert changed.json()["max_devices"] == 0
    make_user("alice", login=False)

    devices = [login(client, "alice") for _ in range(3)]

    assert all(whoami(client, headers).status_code == 200 for headers in devices)


def test_default_device_limit_is_two(client, make_admin):
    admin = make_admin()
    assert client.get("/api/admin/settings", headers=admin["headers"]).json()["max_devices"] == 2


def test_logout_revokes_the_token_on_server(client, make_user):
    alice = make_user("alice")

    assert client.post("/api/auth/logout", headers=alice["headers"]).status_code == 204

    response = whoami(client, alice["headers"])
    assert response.status_code == 401
    assert response.json()["detail"] == "Phiên này đã được đăng xuất."


def test_user_lists_devices_and_revokes_another_one(client, make_user):
    alice = make_user("alice")
    other = login(client, "alice")

    listing = client.get("/api/auth/sessions", headers=alice["headers"]).json()

    assert len(listing) == 2
    assert sum(1 for row in listing if row["current"]) == 1
    other_row = next(row for row in listing if not row["current"])
    assert other_row["device"] == "Chrome trên Windows"
    assert client.delete(f"/api/auth/sessions/{other_row['id']}", headers=alice["headers"]).status_code == 204
    assert whoami(client, other).status_code == 401
    assert whoami(client, alice["headers"]).status_code == 200


def test_user_cannot_revoke_someone_elses_session(client, make_user):
    alice = make_user("alice")
    bob = make_user("bob")
    bob_session = client.get("/api/auth/sessions", headers=bob["headers"]).json()[0]["id"]

    response = client.delete(f"/api/auth/sessions/{bob_session}", headers=alice["headers"])

    assert response.status_code == 404
    assert whoami(client, bob["headers"]).status_code == 200


def test_changing_password_signs_out_other_devices(client, make_user):
    alice = make_user("alice")
    other = login(client, "alice")

    changed = client.post(
        "/api/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "matkhau456"},
        headers=alice["headers"],
    )

    assert changed.status_code == 204
    assert whoami(client, alice["headers"]).status_code == 200
    response = whoami(client, other)
    assert response.status_code == 401
    assert "Mật khẩu vừa được đổi" in response.json()["detail"]


def test_admin_can_sign_out_all_devices_of_a_user(client, make_admin, make_user):
    admin = make_admin()
    alice = make_user("alice")
    other = login(client, "alice")

    response = client.post(f"/api/admin/users/{alice['id']}/revoke-sessions", headers=admin["headers"])

    assert response.status_code == 204
    assert whoami(client, alice["headers"]).json()["detail"] == "Quản trị viên đã đăng xuất phiên này."
    assert whoami(client, other).status_code == 401


def test_websocket_rejects_a_signed_out_session(client, make_user):
    alice = make_user("alice")
    client.post("/api/auth/logout", headers=alice["headers"])

    with pytest.raises(WebSocketDisconnect) as excinfo:
        with client.websocket_connect("/ws") as ws:
            ws.send_json({"type": "auth", "token": alice["token"]})
            ws.receive_text()
    assert excinfo.value.code == 4401


def test_same_account_cannot_join_another_meeting_without_takeover(client, make_user, fake_livekit):
    rooms, removed = fake_livekit
    alice = make_user("alice")
    meeting_a = create_meeting(client, alice, "Họp A")
    meeting_b = create_meeting(client, alice, "Họp B")
    assert client.post(f"/api/meetings/{meeting_a['code']}/join", headers=alice["headers"]).status_code == 200
    identity = f"{alice['id']}-aaaa"
    rooms[meeting_a["code"]] = {identity}

    blocked = client.post(f"/api/meetings/{meeting_b['code']}/join", headers=alice["headers"])
    assert blocked.status_code == 409
    assert "Họp A" in blocked.json()["detail"]

    same_room = client.post(f"/api/meetings/{meeting_a['code']}/join", headers=alice["headers"])
    assert same_room.status_code == 409

    forced = client.post(f"/api/meetings/{meeting_b['code']}/join?force=true", headers=alice["headers"])
    assert forced.status_code == 200
    assert (meeting_a["code"], identity) in removed


def test_same_meeting_from_second_device_needs_takeover(client, make_user, fake_livekit):
    rooms, removed = fake_livekit
    alice = make_user("alice")
    meeting = create_meeting(client, alice, "Họp chung")
    assert client.post(f"/api/meetings/{meeting['code']}/join", headers=alice["headers"]).status_code == 200
    identity = f"{alice['id']}-bbbb"
    rooms[meeting["code"]] = {identity}

    blocked = client.post(f"/api/meetings/{meeting['code']}/join", headers=alice["headers"])
    assert blocked.status_code == 409
    assert "cuộc họp này" in blocked.json()["detail"]

    forced = client.post(f"/api/meetings/{meeting['code']}/join?force=true", headers=alice["headers"])
    assert forced.status_code == 200
    assert (meeting["code"], identity) in removed


def test_stale_participation_does_not_block_joining(client, make_user, fake_livekit):
    alice = make_user("alice")
    meeting_a = create_meeting(client, alice, "Họp A")
    meeting_b = create_meeting(client, alice, "Họp B")
    assert client.post(f"/api/meetings/{meeting_a['code']}/join", headers=alice["headers"]).status_code == 200

    response = client.post(f"/api/meetings/{meeting_b['code']}/join", headers=alice["headers"])

    assert response.status_code == 200


def test_recording_is_limited_to_one_meeting_across_devices(client, make_user, fake_livekit):
    rooms, _ = fake_livekit
    alice = make_user("alice")
    meeting_a = create_meeting(client, alice, "Họp A")
    meeting_b = create_meeting(client, alice, "Họp B")
    started = client.post(f"/api/meetings/{meeting_a['code']}/recordings", headers=alice["headers"])
    assert started.status_code == 201
    rooms[meeting_a["code"]] = {f"{alice['id']}-cccc"}

    blocked = client.post(f"/api/meetings/{meeting_b['code']}/recordings", headers=alice["headers"])
    assert blocked.status_code == 409

    rooms[meeting_a["code"]] = set()
    released = client.post(f"/api/meetings/{meeting_b['code']}/recordings", headers=alice["headers"])
    assert released.status_code == 201

import jwt

from app.config import settings
from app.routers import meetings as meetings_router

PASSWORD = "matkhau123"
PHONE = "0901234567"


def create_meeting(client, owner: dict, title: str, invitee_ids: list[int] | None = None) -> dict:
    response = client.post(
        "/api/meetings",
        json={"title": title, "invitee_ids": invitee_ids or []},
        headers=owner["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


def make_friends(client, first: dict, second: dict) -> None:
    response = client.post(
        "/api/friends/requests",
        json={"username": second["username"]},
        headers=first["headers"],
    )
    assert response.status_code == 201, response.text
    friendship_id = response.json()["id"]
    accept = client.post(f"/api/friends/requests/{friendship_id}/accept", headers=second["headers"])
    assert accept.status_code == 200, accept.text


def test_me_returns_unit_and_phone(client, make_user, unit):
    alice = make_user("alice", "Nguyễn Văn An")
    me = client.get("/api/auth/me", headers=alice["headers"])
    assert me.status_code == 200
    body = me.json()
    assert body["display_name"] == "Nguyễn Văn An"
    assert body["is_admin"] is False
    assert body["phone"] == PHONE
    assert body["unit"]["id"] == unit


def test_wrong_password_is_rejected(client, make_user):
    make_user("alice")
    response = client.post("/api/auth/login", json={"username": "alice", "password": "sai-mat-khau"})
    assert response.status_code == 401


def test_duplicate_username_is_rejected(client, unit):
    body = {"username": "alice", "display_name": "Alice", "password": PASSWORD, "phone": PHONE, "unit_id": unit}
    first = client.post("/api/auth/register", json=body)
    assert first.status_code == 201
    second = client.post("/api/auth/register", json=body)
    assert second.status_code == 409


def test_self_register_can_be_disabled(client, unit, monkeypatch):
    monkeypatch.setattr(settings, "allow_self_register", False)
    options = client.get("/api/auth/options")
    assert options.json()["allow_self_register"] is False

    response = client.post(
        "/api/auth/register",
        json={"username": "bob", "display_name": "Bob", "password": PASSWORD, "phone": PHONE, "unit_id": unit},
    )
    assert response.status_code == 403


def test_login_is_locked_after_repeated_failures(client, make_user):
    make_user("alice")
    for _ in range(5):
        response = client.post("/api/auth/login", json={"username": "alice", "password": "sai"})
        assert response.status_code == 401

    locked = client.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
    assert locked.status_code == 429


def test_change_password(client, make_user):
    alice = make_user("alice")

    wrong = client.post(
        "/api/auth/change-password",
        json={"current_password": "sai-mat-khau", "new_password": "matkhaumoi123"},
        headers=alice["headers"],
    )
    assert wrong.status_code == 400

    ok = client.post(
        "/api/auth/change-password",
        json={"current_password": PASSWORD, "new_password": "matkhaumoi123"},
        headers=alice["headers"],
    )
    assert ok.status_code == 204

    assert client.post("/api/auth/login", json={"username": "alice", "password": PASSWORD}).status_code == 401
    assert client.post("/api/auth/login", json={"username": "alice", "password": "matkhaumoi123"}).status_code == 200


def test_friend_search_and_invite(client, make_user):
    alice = make_user("alice", "Nguyễn Văn An")
    bob = make_user("bob", "Trần Thị Bình")

    found = client.get("/api/users/search", params={"q": "Thị Bình"}, headers=alice["headers"])
    assert found.status_code == 200
    assert [u["username"] for u in found.json()] == ["bob"]

    meeting = create_meeting(client, alice, "Họp dự án", invitee_ids=[bob["id"]])
    assert [i["username"] for i in meeting["invitees"]] == ["bob"]

    bob_meetings = client.get("/api/meetings", headers=bob["headers"]).json()
    assert [m["code"] for m in bob_meetings] == [meeting["code"]]


def test_invite_unknown_user_is_rejected(client, make_user):
    alice = make_user("alice")
    response = client.post(
        "/api/meetings",
        json={"title": "Họp", "invitee_ids": [9999]},
        headers=alice["headers"],
    )
    assert response.status_code == 400


def test_join_gives_unique_identity_each_time(client, make_user):
    alice = make_user("alice")
    meeting = create_meeting(client, alice, "Họp nhanh")

    first = client.post(f"/api/meetings/{meeting['code']}/join", headers=alice["headers"]).json()
    second = client.post(f"/api/meetings/{meeting['code']}/join?force=true", headers=alice["headers"]).json()

    first_identity = jwt.decode(first["token"], options={"verify_signature": False})["sub"]
    second_identity = jwt.decode(second["token"], options={"verify_signature": False})["sub"]
    assert first_identity.startswith(f"{alice['id']}-")
    assert second_identity.startswith(f"{alice['id']}-")
    assert first_identity != second_identity
    assert first["is_host"] is True


def test_chat_history_is_saved_in_order(client, make_user):
    alice = make_user("alice", "Nguyễn Văn An")
    bob = make_user("bob", "Trần Thị Bình")
    meeting = create_meeting(client, alice, "Họp", invitee_ids=[bob["id"]])
    url = f"/api/meetings/{meeting['code']}/messages"

    first = client.post(url, json={"text": "Chào cả nhà"}, headers=alice["headers"])
    assert first.status_code == 201
    assert first.json()["sender_name"] == "Nguyễn Văn An"

    client.post(url, json={"text": "Chào An, có nghe rõ không?"}, headers=bob["headers"])

    history = client.get(url, headers=bob["headers"])
    assert history.status_code == 200
    assert [m["text"] for m in history.json()] == ["Chào cả nhà", "Chào An, có nghe rõ không?"]
    assert history.json()[0]["sender_id"] == alice["id"]


def test_chat_blank_message_is_rejected(client, make_user):
    alice = make_user("alice")
    meeting = create_meeting(client, alice, "Họp")
    response = client.post(
        f"/api/meetings/{meeting['code']}/messages",
        json={"text": "   "},
        headers=alice["headers"],
    )
    assert response.status_code == 400


def test_chat_is_blocked_for_outsiders(client, make_user):
    alice = make_user("alice")
    carol = make_user("carol")
    meeting = create_meeting(client, alice, "Họp kín")
    url = f"/api/meetings/{meeting['code']}/messages"

    assert client.get(url, headers=carol["headers"]).status_code == 403
    assert client.post(url, json={"text": "xin chào"}, headers=carol["headers"]).status_code == 403


def test_chat_is_closed_after_meeting_ends(client, make_user):
    alice = make_user("alice")
    meeting = create_meeting(client, alice, "Họp")
    url = f"/api/meetings/{meeting['code']}/messages"

    assert client.post(f"/api/meetings/{meeting['code']}/end", headers=alice["headers"]).status_code == 204
    assert client.post(url, json={"text": "còn ai không"}, headers=alice["headers"]).status_code == 410


def test_host_can_remove_participant(client, make_user, monkeypatch):
    alice = make_user("alice")
    bob = make_user("bob")
    meeting = create_meeting(client, alice, "Họp", invitee_ids=[bob["id"]])
    calls = []

    async def fake_remove(room: str, identity: str) -> None:
        calls.append((room, identity))

    monkeypatch.setattr(meetings_router, "remove_participant", fake_remove)
    url = f"/api/meetings/{meeting['code']}/participants/{bob['id']}-abcd1234/remove"

    denied = client.post(url, headers=bob["headers"])
    assert denied.status_code == 403

    own = client.post(
        f"/api/meetings/{meeting['code']}/participants/{alice['id']}-abcd1234/remove",
        headers=alice["headers"],
    )
    assert own.status_code == 400

    ok = client.post(url, headers=alice["headers"])
    assert ok.status_code == 204
    assert calls == [(meeting["code"], f"{bob['id']}-abcd1234")]


def test_remove_participant_reports_livekit_failure(client, make_user, monkeypatch):
    alice = make_user("alice")
    meeting = create_meeting(client, alice, "Họp")

    async def failing_remove(room: str, identity: str) -> None:
        raise RuntimeError("livekit down")

    monkeypatch.setattr(meetings_router, "remove_participant", failing_remove)
    response = client.post(
        f"/api/meetings/{meeting['code']}/participants/99-abcd1234/remove",
        headers=alice["headers"],
    )
    assert response.status_code == 400


def test_admin_endpoints_require_admin(client, make_user):
    alice = make_user("alice")
    assert client.get("/api/admin/users", headers=alice["headers"]).status_code == 403


def test_admin_manages_users(client, make_user, make_admin, unit):
    admin = make_admin()
    bob = make_user("bob", "Bob")
    headers = admin["headers"]

    listing = client.get("/api/admin/users", headers=headers)
    assert listing.status_code == 200
    assert {u["username"] for u in listing.json()} == {"admin", "bob"}

    payload = {"username": "carol", "display_name": "Carol", "password": PASSWORD, "phone": PHONE, "unit_id": unit}
    created = client.post("/api/admin/users", json=payload, headers=headers)
    assert created.status_code == 201
    assert created.json()["is_admin"] is False
    assert created.json()["unit_id"] == unit

    duplicate = client.post("/api/admin/users", json=payload, headers=headers)
    assert duplicate.status_code == 409

    locked = client.patch(f"/api/admin/users/{bob['id']}", json={"is_active": False}, headers=headers)
    assert locked.status_code == 200
    assert locked.json()["is_active"] is False
    assert client.post("/api/auth/login", json={"username": "bob", "password": PASSWORD}).status_code == 401

    reset = client.patch(
        f"/api/admin/users/{bob['id']}",
        json={"is_active": True, "password": "matkhaumoi123"},
        headers=headers,
    )
    assert reset.status_code == 200
    assert client.post("/api/auth/login", json={"username": "bob", "password": "matkhaumoi123"}).status_code == 200

    promoted = client.patch(f"/api/admin/users/{bob['id']}", json={"is_admin": True}, headers=headers)
    assert promoted.json()["is_admin"] is True


def test_admin_cannot_lock_or_demote_self(client, make_admin):
    admin = make_admin()
    assert client.patch(f"/api/admin/users/{admin['id']}", json={"is_active": False}, headers=admin["headers"]).status_code == 400
    assert client.patch(f"/api/admin/users/{admin['id']}", json={"is_admin": False}, headers=admin["headers"]).status_code == 400


def test_admin_update_unknown_user_returns_404(client, make_admin):
    admin = make_admin()
    response = client.patch("/api/admin/users/9999", json={"is_active": False}, headers=admin["headers"])
    assert response.status_code == 404

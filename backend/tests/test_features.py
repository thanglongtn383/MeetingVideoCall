from datetime import datetime, timedelta, timezone
from pathlib import Path

from app.config import settings
from app.database import SessionLocal
from app.models import Recording

PASSWORD = "matkhau123"
PHONE = "0901234567"


def register(client, unit_id: int, username: str = "newbie", **overrides):
    body = {
        "username": username,
        "display_name": "Người mới",
        "password": PASSWORD,
        "phone": PHONE,
        "unit_id": unit_id,
    }
    body.update(overrides)
    return client.post("/api/auth/register", json=body)


def create_meeting(client, owner: dict, title: str = "Họp", invitee_ids: list[int] | None = None) -> dict:
    response = client.post(
        "/api/meetings",
        json={"title": title, "invitee_ids": invitee_ids or []},
        headers=owner["headers"],
    )
    assert response.status_code == 201, response.text
    return response.json()


def make_friends(client, first: dict, second: dict) -> None:
    response = client.post("/api/friends/requests", json={"username": second["username"]}, headers=first["headers"])
    assert response.status_code == 201, response.text
    accept = client.post(f"/api/friends/requests/{response.json()['id']}/accept", headers=second["headers"])
    assert accept.status_code == 200, accept.text


def test_self_registration_waits_for_admin_approval(client, unit, make_admin):
    response = register(client, unit)
    assert response.status_code == 201
    assert response.json()["status"] == "pending"
    assert response.json()["access_token"] is None

    blocked = client.post("/api/auth/login", json={"username": "newbie", "password": PASSWORD})
    assert blocked.status_code == 403
    assert "phê duyệt" in blocked.json()["detail"]

    admin = make_admin()
    pending = client.get("/api/admin/registrations", headers=admin["headers"]).json()
    assert [u["username"] for u in pending] == ["newbie"]
    user_id = pending[0]["id"]

    approved = client.post(f"/api/admin/users/{user_id}/approve", headers=admin["headers"])
    assert approved.status_code == 200
    assert approved.json()["approval_status"] == "approved"

    login = client.post("/api/auth/login", json={"username": "newbie", "password": PASSWORD})
    assert login.status_code == 200


def test_rejected_registration_cannot_login(client, unit, make_admin):
    register(client, unit)
    admin = make_admin()
    user_id = client.get("/api/admin/registrations", headers=admin["headers"]).json()[0]["id"]
    assert client.post(f"/api/admin/users/{user_id}/reject", headers=admin["headers"]).status_code == 200

    response = client.post("/api/auth/login", json={"username": "newbie", "password": PASSWORD})
    assert response.status_code == 403
    assert "từ chối" in response.json()["detail"]


def test_registration_active_when_approval_disabled(client, unit, make_admin):
    admin = make_admin()
    update = client.put(
        "/api/admin/settings",
        json={"require_registration_approval": False},
        headers=admin["headers"],
    )
    assert update.status_code == 200
    assert update.json()["require_registration_approval"] is False

    response = register(client, unit)
    assert response.status_code == 201
    assert response.json()["status"] == "active"
    assert response.json()["access_token"]
    assert response.json()["user"]["unit"]["id"] == unit


def test_registration_requires_phone_and_unit(client, unit):
    missing_phone = client.post(
        "/api/auth/register",
        json={"username": "abc", "display_name": "Abc", "password": PASSWORD, "unit_id": unit},
    )
    assert missing_phone.status_code == 422

    bad_phone = register(client, unit, phone="abc")
    assert bad_phone.status_code == 422

    unknown_unit = register(client, 9999)
    assert unknown_unit.status_code == 400


def test_org_tree_and_members_by_unit(client, make_user, make_admin, make_unit):
    admin = make_admin()
    org_id = make_unit("Cơ quan A", kind="org")
    kh_id = make_unit("Phòng Kế hoạch", parent_id=org_id)
    tc_id = make_unit("Phòng Tài chính", parent_id=org_id)
    make_user("kh1", "Nhân viên KH", unit_id=kh_id)
    make_user("tc1", "Nhân viên TC", unit_id=tc_id)

    tree = client.get("/api/org/tree", headers=admin["headers"]).json()
    org_node = next(n for n in tree if n["name"] == "Cơ quan A")
    assert [c["name"] for c in org_node["children"]] == ["Phòng Kế hoạch", "Phòng Tài chính"]
    assert org_node["children"][0]["member_count"] == 1

    everyone = client.get("/api/org/members", params={"unit_id": org_id}, headers=admin["headers"]).json()
    assert sorted(m["username"] for m in everyone) == ["kh1", "tc1"]

    only_kh = client.get("/api/org/members", params={"unit_id": kh_id}, headers=admin["headers"]).json()
    assert [m["username"] for m in only_kh] == ["kh1"]
    assert only_kh[0]["unit_name"] == "Phòng Kế hoạch"
    assert only_kh[0]["relation"] == "none"


def test_org_members_show_friendship_relation(client, make_user, make_unit):
    unit_id = make_unit("Phòng Kế hoạch")
    alice = make_user("alice", unit_id=unit_id)
    bob = make_user("bob", unit_id=unit_id)
    make_friends(client, alice, bob)

    members = client.get("/api/org/members", params={"unit_id": unit_id}, headers=alice["headers"]).json()
    assert members[0]["username"] == "bob"
    assert members[0]["relation"] == "friends"


def test_org_unit_delete_and_move_rules(client, make_user, make_admin, make_unit):
    admin = make_admin()
    headers = admin["headers"]
    org_id = make_unit("Cơ quan B", kind="org")
    dept_id = make_unit("Phòng Hành chính", parent_id=org_id)

    cycle = client.patch(f"/api/admin/org/{org_id}", json={"parent_id": dept_id}, headers=headers)
    assert cycle.status_code == 400

    has_children = client.delete(f"/api/admin/org/{org_id}", headers=headers)
    assert has_children.status_code == 409

    make_user("hc1", unit_id=dept_id)
    has_members = client.delete(f"/api/admin/org/{dept_id}", headers=headers)
    assert has_members.status_code == 409

    empty = make_unit("Phòng trống", parent_id=org_id)
    assert client.delete(f"/api/admin/org/{empty}", headers=headers).status_code == 204


def test_admin_settings_change_login_lock(client, make_user, make_admin):
    alice = make_user("alice")
    admin = make_admin()
    client.put("/api/admin/settings", json={"login_max_failures": 2}, headers=admin["headers"])

    for _ in range(2):
        assert client.post("/api/auth/login", json={"username": "alice", "password": "sai"}).status_code == 401
    locked = client.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})
    assert locked.status_code == 429

    current = client.get("/api/admin/settings", headers=admin["headers"]).json()
    assert current["login_max_failures"] == 2
    assert current["company_name"] == "MeetHub"
    assert alice["id"]


def test_login_attempts_are_logged(client, make_user, make_admin):
    make_user("alice")
    admin = make_admin()
    client.post("/api/auth/login", json={"username": "alice", "password": "sai"})
    client.post("/api/auth/login", json={"username": "alice", "password": PASSWORD})

    everything = client.get("/api/admin/login-logs", params={"username": "alice"}, headers=admin["headers"]).json()
    assert [entry["success"] for entry in everything] == [True, False, True]
    assert everything[1]["reason"] == "Sai tên đăng nhập hoặc mật khẩu"
    assert everything[0]["user_agent"] is not None

    failures = client.get(
        "/api/admin/login-logs",
        params={"success": "false"},
        headers=admin["headers"],
    ).json()
    assert all(entry["success"] is False for entry in failures)


def test_meeting_code_is_a_nine_digit_number(client, make_user):
    alice = make_user("alice")
    meeting = create_meeting(client, alice)
    assert meeting["code"].isdigit()
    assert len(meeting["code"]) == 9


def test_outsider_needs_department_head_approval(client, make_user, make_unit):
    host_unit = make_unit("Phòng Kế hoạch")
    other_unit = make_unit("Phòng Tài chính")
    alice = make_user("alice", unit_id=host_unit)
    head = make_user("hung", "Trưởng phòng Hùng", unit_id=host_unit, is_unit_head=True)
    carol = make_user("carol", unit_id=other_unit)
    meeting = create_meeting(client, alice, "Họp kế hoạch")

    request = client.post(f"/api/meetings/{meeting['code']}/request-access", headers=carol["headers"])
    assert request.status_code == 200
    assert request.json()["status"] == "pending"
    request_id = request.json()["request_id"]

    assert client.post(f"/api/meetings/{meeting['code']}/join", headers=carol["headers"]).status_code == 403

    again = client.post(f"/api/meetings/{meeting['code']}/request-access", headers=carol["headers"])
    assert again.json()["request_id"] == request_id

    pending = client.get("/api/join-requests/pending", headers=head["headers"]).json()
    assert [p["id"] for p in pending] == [request_id]

    outsider_view = client.get("/api/join-requests/pending", headers=carol["headers"]).json()
    assert outsider_view == []
    assert client.post(f"/api/join-requests/{request_id}/approve", headers=carol["headers"]).status_code == 403

    approved = client.post(f"/api/join-requests/{request_id}/approve", headers=head["headers"])
    assert approved.status_code == 200
    assert approved.json()["status"] == "approved"

    assert client.post(f"/api/meetings/{meeting['code']}/join", headers=carol["headers"]).status_code == 200
    assert client.post(f"/api/meetings/{meeting['code']}/request-access", headers=carol["headers"]).json()["status"] == "allowed"


def test_host_can_deny_request(client, make_user, unit):
    alice = make_user("alice", unit_id=unit)
    dave = make_user("dave")
    meeting = create_meeting(client, alice)

    request_id = client.post(f"/api/meetings/{meeting['code']}/request-access", headers=dave["headers"]).json()["request_id"]
    denied = client.post(f"/api/join-requests/{request_id}/deny", headers=alice["headers"])
    assert denied.status_code == 200
    assert denied.json()["status"] == "denied"
    assert client.post(f"/api/meetings/{meeting['code']}/join", headers=dave["headers"]).status_code == 403

    decided_again = client.post(f"/api/join-requests/{request_id}/approve", headers=alice["headers"])
    assert decided_again.status_code == 409


def test_request_access_to_ended_meeting_is_gone(client, make_user):
    alice = make_user("alice")
    dave = make_user("dave")
    meeting = create_meeting(client, alice)
    client.post(f"/api/meetings/{meeting['code']}/end", headers=alice["headers"])
    response = client.post(f"/api/meetings/{meeting['code']}/request-access", headers=dave["headers"])
    assert response.status_code == 410


def test_every_member_records_a_private_copy(client, make_user):
    alice = make_user("alice", "Nguyễn Văn An")
    bob = make_user("bob")
    meeting = create_meeting(client, alice, "Họp báo cáo", invitee_ids=[bob["id"]])

    start = client.post(f"/api/meetings/{meeting['code']}/recordings", headers=alice["headers"])
    assert start.status_code == 201
    alice_id = start.json()["id"]
    assert client.post(f"/api/meetings/{meeting['code']}/recordings", headers=alice["headers"]).status_code == 409
    bob_start = client.post(f"/api/meetings/{meeting['code']}/recordings", headers=bob["headers"])
    assert bob_start.status_code == 201
    bob_id = bob_start.json()["id"]

    chunk_url = f"/api/recordings/{alice_id}/chunks"
    assert client.post(chunk_url, content=b"abc", headers=alice["headers"]).json()["size_bytes"] == 3
    assert client.post(chunk_url, content=b"defg", headers=alice["headers"]).json()["size_bytes"] == 7
    assert client.post(chunk_url, content=b"x", headers=bob["headers"]).status_code == 403
    client.post(f"/api/recordings/{bob_id}/chunks", content=b"bob", headers=bob["headers"])

    stop = client.post(f"/api/recordings/{alice_id}/stop", json={"duration_seconds": 12}, headers=alice["headers"])
    assert stop.status_code == 200
    assert stop.json()["status"] == "finished"
    assert stop.json()["size_bytes"] == 7
    assert stop.json()["duration_seconds"] == 12
    client.post(f"/api/recordings/{bob_id}/stop", json={"duration_seconds": 3}, headers=bob["headers"])

    alice_rows = client.get("/api/recordings", headers=alice["headers"]).json()
    assert [r["id"] for r in alice_rows] == [alice_id]
    assert alice_rows[0]["title"] == "Họp báo cáo"
    assert [r["id"] for r in client.get("/api/recordings", headers=bob["headers"]).json()] == [bob_id]

    download = client.get(f"/api/recordings/{alice_id}/file", headers=alice["headers"])
    assert download.status_code == 200
    assert download.content == b"abcdefg"
    assert client.get(f"/api/recordings/{alice_id}/file", headers=bob["headers"]).status_code == 403
    assert client.delete(f"/api/recordings/{alice_id}", headers=bob["headers"]).status_code == 403

    assert client.delete(f"/api/recordings/{alice_id}", headers=alice["headers"]).status_code == 204
    assert client.get("/api/recordings", headers=alice["headers"]).json() == []
    assert not any(Path(settings.recordings_path).glob(f"{meeting['code']}-*-u{alice['id']}-*.webm"))


def test_outsider_cannot_record_meeting(client, make_user):
    alice = make_user("alice")
    carol = make_user("carol")
    meeting = create_meeting(client, alice)
    response = client.post(f"/api/meetings/{meeting['code']}/recordings", headers=carol["headers"])
    assert response.status_code == 403


def test_admin_purges_recordings_older_than_retention(client, make_user, make_admin):
    alice = make_user("alice")
    admin = make_admin()
    assert client.get("/api/auth/options").json()["recording_retention_days"] == 0
    rejected = client.put("/api/admin/settings", json={"recording_retention_days": -1}, headers=admin["headers"])
    assert rejected.status_code == 422
    client.put("/api/admin/settings", json={"recording_retention_days": 7}, headers=admin["headers"])

    old_id = client.post("/api/screen-recordings", json={"title": "Cũ"}, headers=alice["headers"]).json()["id"]
    client.post(f"/api/recordings/{old_id}/stop", json={"duration_seconds": 1}, headers=alice["headers"])
    new_id = client.post("/api/screen-recordings", json={"title": "Mới"}, headers=alice["headers"]).json()["id"]
    client.post(f"/api/recordings/{new_id}/stop", json={"duration_seconds": 1}, headers=alice["headers"])
    with SessionLocal() as db:
        row = db.get(Recording, old_id)
        row.started_at = datetime.now(timezone.utc) - timedelta(days=10)
        db.commit()

    response = client.post("/api/admin/recordings/purge", headers=admin["headers"])
    assert response.status_code == 200
    assert response.json() == {"deleted": 1}
    assert [r["id"] for r in client.get("/api/recordings", headers=alice["headers"]).json()] == [new_id]

    client.put("/api/admin/settings", json={"recording_retention_days": 0}, headers=admin["headers"])
    assert client.post("/api/admin/recordings/purge", headers=admin["headers"]).json() == {"deleted": 0}


def test_meeting_start_time_is_set_by_first_join(client, make_user):
    alice = make_user("alice")
    bob = make_user("bob")
    meeting = create_meeting(client, alice, invitee_ids=[bob["id"]])
    first = client.post(f"/api/meetings/{meeting['code']}/join", headers=alice["headers"]).json()
    started = first["meeting"]["started_at"]
    assert started is not None
    second = client.post(f"/api/meetings/{meeting['code']}/join", headers=bob["headers"]).json()
    assert second["meeting"]["started_at"] == started


def test_outsider_cannot_see_recording(client, make_user):
    alice = make_user("alice")
    carol = make_user("carol")
    meeting = create_meeting(client, alice)
    recording_id = client.post(f"/api/meetings/{meeting['code']}/recordings", headers=alice["headers"]).json()["id"]
    client.post(f"/api/recordings/{recording_id}/stop", json={"duration_seconds": 1}, headers=alice["headers"])

    assert client.get("/api/recordings", headers=carol["headers"]).json() == []
    assert client.get(f"/api/recordings/{recording_id}/file", headers=carol["headers"]).status_code == 403


def test_recording_can_be_disabled_by_admin(client, make_user, make_admin):
    alice = make_user("alice")
    admin = make_admin()
    client.put("/api/admin/settings", json={"recording_enabled": False}, headers=admin["headers"])
    meeting = create_meeting(client, alice)
    response = client.post(f"/api/meetings/{meeting['code']}/recordings", headers=alice["headers"])
    assert response.status_code == 403
    assert client.get("/api/auth/options").json()["recording_enabled"] is False


def test_ending_meeting_marks_running_recording_interrupted(client, make_user):
    alice = make_user("alice")
    meeting = create_meeting(client, alice)
    recording_id = client.post(f"/api/meetings/{meeting['code']}/recordings", headers=alice["headers"]).json()["id"]
    client.post(f"/api/meetings/{meeting['code']}/end", headers=alice["headers"])
    rows = client.get("/api/recordings", headers=alice["headers"]).json()
    assert rows[0]["id"] == recording_id
    assert rows[0]["status"] == "interrupted"


def test_screen_recording_is_visible_only_to_its_owner(client, make_user, make_admin):
    alice = make_user("alice")
    bob = make_user("bob")
    admin = make_admin()
    start = client.post("/api/screen-recordings", json={"title": "Demo màn hình"}, headers=alice["headers"])
    assert start.status_code == 201
    recording_id = start.json()["id"]
    assert client.post(f"/api/recordings/{recording_id}/chunks", content=b"abc", headers=alice["headers"]).status_code == 200
    stop = client.post(f"/api/recordings/{recording_id}/stop", json={"duration_seconds": 5}, headers=alice["headers"])
    assert stop.status_code == 200

    own = client.get("/api/recordings", headers=alice["headers"]).json()
    assert [r["id"] for r in own] == [recording_id]
    assert own[0]["kind"] == "screen"
    assert own[0]["meeting_code"] is None
    assert own[0]["title"] == "Demo màn hình"
    assert client.get("/api/recordings", headers=bob["headers"]).json() == []
    assert client.get("/api/recordings", headers=admin["headers"]).json() == []

    assert client.get(f"/api/recordings/{recording_id}/file", headers=alice["headers"]).content == b"abc"
    assert client.get(f"/api/recordings/{recording_id}/file", headers=bob["headers"]).status_code == 403
    assert client.get(f"/api/recordings/{recording_id}/file", headers=admin["headers"]).status_code == 403
    assert client.delete(f"/api/recordings/{recording_id}", headers=admin["headers"]).status_code == 403
    assert client.delete(f"/api/recordings/{recording_id}", headers=alice["headers"]).status_code == 204


def test_screen_recording_ignores_meeting_visibility(client, make_user):
    alice = make_user("alice")
    bob = make_user("bob")
    create_meeting(client, alice, invitee_ids=[bob["id"]])
    recording_id = client.post("/api/screen-recordings", json={}, headers=bob["headers"]).json()["id"]
    client.post(f"/api/recordings/{recording_id}/stop", json={"duration_seconds": 1}, headers=bob["headers"])

    assert [r["id"] for r in client.get("/api/recordings", headers=alice["headers"]).json()] == []
    assert client.get(f"/api/recordings/{recording_id}/file", headers=alice["headers"]).status_code == 403


def test_screen_recording_respects_admin_switch(client, make_user, make_admin):
    alice = make_user("alice")
    admin = make_admin()
    client.put("/api/admin/settings", json={"recording_enabled": False}, headers=admin["headers"])
    response = client.post("/api/screen-recordings", json={"title": "x"}, headers=alice["headers"])
    assert response.status_code == 403


def test_new_screen_recording_closes_stale_one(client, make_user):
    alice = make_user("alice")
    first = client.post("/api/screen-recordings", json={}, headers=alice["headers"]).json()["id"]
    second = client.post("/api/screen-recordings", json={}, headers=alice["headers"]).json()["id"]
    rows = {r["id"]: (r["status"], r["title"]) for r in client.get("/api/recordings", headers=alice["headers"]).json()}
    assert rows == {first: ("interrupted", "Quay màn hình"), second: ("recording", "Quay màn hình")}


def test_call_log_records_participants(client, make_user, make_admin):
    alice = make_user("alice")
    bob = make_user("bob")
    admin = make_admin()
    meeting = create_meeting(client, alice, "Họp tuần", invitee_ids=[bob["id"]])

    client.post(f"/api/meetings/{meeting['code']}/join", headers=alice["headers"])
    client.post(f"/api/meetings/{meeting['code']}/join", headers=bob["headers"])
    client.post(f"/api/meetings/{meeting['code']}/leave", headers=bob["headers"])
    client.post(f"/api/meetings/{meeting['code']}/end", headers=alice["headers"])

    logs = client.get("/api/admin/calls", headers=admin["headers"]).json()
    entry = next(item for item in logs if item["code"] == meeting["code"])
    assert entry["host_name"] == "Alice"
    assert entry["ended_at"] is not None
    assert entry["is_direct"] is False
    names = {p["name"]: p for p in entry["participants"]}
    assert set(names) == {"Alice", "Bob"}
    assert names["Bob"]["left_at"] is not None
    assert names["Alice"]["left_at"] is not None

    by_title = client.get("/api/admin/calls", params={"q": "Họp tuần"}, headers=admin["headers"]).json()
    assert [item["code"] for item in by_title] == [meeting["code"]]

    forbidden = client.get("/api/admin/calls", headers=bob["headers"])
    assert forbidden.status_code == 403


def test_bulk_friend_requests_skip_invalid_targets(client, make_user):
    alice = make_user("alice")
    bob = make_user("bob")
    carol = make_user("carol")
    dave = make_user("dave")
    make_friends(client, alice, dave)

    response = client.post(
        "/api/friends/requests/bulk",
        json={"user_ids": [bob["id"], carol["id"], dave["id"], alice["id"], 9999]},
        headers=alice["headers"],
    )
    assert response.status_code == 200
    body = response.json()
    assert sorted(body["sent"]) == sorted([bob["id"], carol["id"]])
    assert {s["user_id"] for s in body["skipped"]} == {dave["id"], alice["id"], 9999}

    outgoing = client.get("/api/friends", headers=alice["headers"]).json()["outgoing"]
    assert sorted(o["addressee"]["username"] for o in outgoing) == ["bob", "carol"]


def test_removed_approval_blocks_existing_token(client, make_user, make_admin):
    bob = make_user("bob")
    admin = make_admin()
    assert client.get("/api/auth/me", headers=bob["headers"]).status_code == 200
    client.post(f"/api/admin/users/{bob['id']}/reject", headers=admin["headers"])
    assert client.get("/api/auth/me", headers=bob["headers"]).status_code == 401


def test_public_units_list_for_registration(client, unit, make_unit):
    child = make_unit("Tổ kỹ thuật", kind="dept", parent_id=unit)
    res = client.get("/api/auth/units")
    assert res.status_code == 200
    ids = {row["id"] for row in res.json()}
    assert unit in ids and child in ids
    assert all(set(row) >= {"id", "name", "kind", "parent_id"} for row in res.json())


def test_user_sees_only_own_login_logs(client, make_user):
    alice = make_user("alice")
    bob = make_user("bob")
    client.post("/api/auth/login", json={"username": "alice", "password": "sai"})
    client.post("/api/auth/login", json={"username": "bob", "password": PASSWORD})

    mine = client.get("/api/auth/login-logs", headers=alice["headers"])
    assert mine.status_code == 200
    rows = mine.json()
    assert rows and all(row["username"] == "alice" for row in rows)
    assert [row["success"] for row in rows] == [False, True]
    bobs = client.get("/api/auth/login-logs", headers=bob["headers"]).json()
    assert all(row["username"] == "bob" for row in bobs)

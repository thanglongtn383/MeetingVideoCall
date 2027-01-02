from datetime import datetime, timedelta, timezone
from app.database import SessionLocal
from app.series_service import APP_TZ, due_reminders
from app.settings_service import update_settings


def create_meeting(client, owner, title, invitees, scheduled_start=None):
    body = {"title": title, "invitee_ids": invitees}
    if scheduled_start is not None:
        body["scheduled_start"] = scheduled_start.isoformat()
    response = client.post("/api/meetings", json=body, headers=owner["headers"])
    assert response.status_code == 201, response.text
    return response.json()


def test_notes_are_private_to_their_author(client, make_user):
    alice = make_user("alice")
    bob = make_user("bob")
    meeting = create_meeting(client, alice, "Họp ghi chú", [bob["id"]])
    code = meeting["code"]

    response = client.post(f"/api/meetings/{code}/notes", json={"text": "Ý của Alice"}, headers=alice["headers"])
    assert response.status_code == 201, response.text
    note_id = response.json()["id"]
    client.post(f"/api/meetings/{code}/notes", json={"text": "Ý của Bob"}, headers=bob["headers"])

    alice_notes = client.get(f"/api/meetings/{code}/notes", headers=alice["headers"]).json()
    bob_notes = client.get(f"/api/meetings/{code}/notes", headers=bob["headers"]).json()
    assert [n["text"] for n in alice_notes] == ["Ý của Alice"]
    assert [n["text"] for n in bob_notes] == ["Ý của Bob"]

    forbidden = client.delete(f"/api/meetings/{code}/notes/{note_id}", headers=bob["headers"])
    assert forbidden.status_code == 404

    removed = client.delete(f"/api/meetings/{code}/notes/{note_id}", headers=alice["headers"])
    assert removed.status_code == 204
    assert client.get(f"/api/meetings/{code}/notes", headers=alice["headers"]).json() == []


def test_notes_require_access_to_the_meeting(client, make_user):
    alice = make_user("alice")
    carol = make_user("carol")
    meeting = create_meeting(client, alice, "Họp kín", [])

    response = client.post(f"/api/meetings/{meeting['code']}/notes", json={"text": "xin chào"}, headers=carol["headers"])

    assert response.status_code == 403


def test_only_host_edits_minutes_and_invitees_read_them(client, make_user):
    alice = make_user("alice")
    bob = make_user("bob")
    meeting = create_meeting(client, alice, "Họp biên bản", [bob["id"]])
    code = meeting["code"]
    payload = {
        "summary": "Thống nhất lịch triển khai",
        "discussion": "Bàn về hạ tầng",
        "decisions": "Triển khai vào quý sau",
        "actions": [
            {"task": "Viết tài liệu", "owner": "Bob", "due_date": "2027-02-01", "done": False},
            {"task": "Đặt máy chủ", "owner": "Alice", "due_date": "", "done": True},
        ],
    }

    denied = client.put(f"/api/meetings/{code}/minutes", json=payload, headers=bob["headers"])
    assert denied.status_code == 403

    saved = client.put(f"/api/meetings/{code}/minutes", json=payload, headers=alice["headers"])
    assert saved.status_code == 200, saved.text
    assert [a["task"] for a in saved.json()["actions"]] == ["Viết tài liệu", "Đặt máy chủ"]

    as_invitee = client.get(f"/api/meetings/{code}/minutes", headers=bob["headers"]).json()
    assert as_invitee["summary"] == "Thống nhất lịch triển khai"
    assert as_invitee["can_edit"] is False
    assert as_invitee["updated_by_name"]

    as_host = client.get(f"/api/meetings/{code}/minutes", headers=alice["headers"]).json()
    assert as_host["can_edit"] is True


def test_minutes_export_returns_word_document(client, make_user):
    alice = make_user("alice")
    meeting = create_meeting(client, alice, "Họp xuất file", [])
    code = meeting["code"]
    client.put(
        f"/api/meetings/{code}/minutes",
        json={"summary": "Tóm tắt", "actions": [{"task": "Việc một", "owner": "", "due_date": "", "done": False}]},
        headers=alice["headers"],
    )

    response = client.get(f"/api/meetings/{code}/minutes/export", headers=alice["headers"])

    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/vnd.openxmlformats")
    assert response.content[:2] == b"PK"
    assert f"bien-ban-{code}.docx" in response.headers["content-disposition"]


def test_weekly_series_creates_meetings_for_host_and_invitees(client, make_user):
    alice = make_user("alice")
    bob = make_user("bob")
    today = datetime.now(APP_TZ).date()
    first = today + timedelta(days=10)
    body = {
        "title": "Sinh hoạt tuần",
        "weekdays": list(range(7)),
        "start_time": "23:59",
        "start_date": first.isoformat(),
        "end_date": (first + timedelta(days=2)).isoformat(),
        "invitee_ids": [bob["id"]],
    }

    response = client.post("/api/series", json=body, headers=alice["headers"])

    assert response.status_code == 201, response.text
    series = response.json()
    assert series["weekdays"] == list(range(7))
    assert series["next_meeting_code"] is not None
    expected_first = datetime.combine(first, datetime.min.time().replace(hour=23, minute=59), tzinfo=APP_TZ)
    assert datetime.fromisoformat(series["next_start"]) == expected_first.astimezone(timezone.utc)

    bob_meetings = client.get("/api/meetings", headers=bob["headers"]).json()
    assert sum(1 for m in bob_meetings if m["title"] == "Sinh hoạt tuần") == 3


def test_series_rejects_end_before_start(client, make_user):
    alice = make_user("alice")
    today = datetime.now(APP_TZ).date()
    body = {
        "title": "Sai ngày",
        "weekdays": [1],
        "start_time": "08:00",
        "start_date": (today + timedelta(days=5)).isoformat(),
        "end_date": (today + timedelta(days=1)).isoformat(),
    }

    response = client.post("/api/series", json=body, headers=alice["headers"])

    assert response.status_code == 400


def test_cancel_series_is_host_only_and_removes_future_meetings(client, make_user):
    alice = make_user("alice")
    bob = make_user("bob")
    today = datetime.now(APP_TZ).date()
    body = {
        "title": "Sẽ hủy",
        "weekdays": list(range(7)),
        "start_time": "23:59",
        "start_date": (today + timedelta(days=10)).isoformat(),
        "end_date": (today + timedelta(days=11)).isoformat(),
        "invitee_ids": [bob["id"]],
    }
    series_id = client.post("/api/series", json=body, headers=alice["headers"]).json()["id"]

    denied = client.delete(f"/api/series/{series_id}", headers=bob["headers"])
    assert denied.status_code == 403

    removed = client.delete(f"/api/series/{series_id}", headers=alice["headers"])
    assert removed.status_code == 204

    assert client.get("/api/series", headers=alice["headers"]).json() == []
    assert not any(m["title"] == "Sẽ hủy" for m in client.get("/api/meetings", headers=bob["headers"]).json())


def test_reminder_is_sent_once_to_host_and_invitees(client, make_user):
    alice = make_user("alice")
    bob = make_user("bob")
    start = datetime.now(timezone.utc) + timedelta(minutes=5)
    meeting = create_meeting(client, alice, "Nhắc việc", [bob["id"]], scheduled_start=start)

    with SessionLocal() as db:
        update_settings(db, {"reminder_minutes": 10})
        first = due_reminders(db)
    mine = [(uids, payload) for uids, payload in first if payload["data"]["code"] == meeting["code"]]
    assert len(mine) == 1
    recipients, payload = mine[0]
    assert payload["type"] == "meeting_reminder"
    assert set(recipients) == {alice["id"], bob["id"]}

    with SessionLocal() as db:
        again = due_reminders(db)
    assert not any(p["data"]["code"] == meeting["code"] for _, p in again)


def test_reminders_can_be_disabled(client, make_user):
    alice = make_user("alice")
    start = datetime.now(timezone.utc) + timedelta(minutes=5)
    meeting = create_meeting(client, alice, "Tắt nhắc", [], scheduled_start=start)

    with SessionLocal() as db:
        update_settings(db, {"reminder_minutes": 0})
        deliveries = due_reminders(db)
        update_settings(db, {"reminder_minutes": 10})

    assert not any(p["data"]["code"] == meeting["code"] for _, p in deliveries)

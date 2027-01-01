import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../lib/api.js";
import { useRealtime } from "../lib/realtime.js";
import JoinByCode from "../components/JoinByCode.jsx";
import PendingApprovals from "../components/PendingApprovals.jsx";

function formatTime(value) {
  return value ? new Date(value).toLocaleString("vi-VN") : "Không hẹn giờ";
}

export default function Dashboard() {
  const navigate = useNavigate();
  const [meetings, setMeetings] = useState([]);
  const [friends, setFriends] = useState([]);
  const [invitees, setInvitees] = useState([]);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [title, setTitle] = useState("");
  const [start, setStart] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const loadMeetings = useCallback(() => {
    api("/meetings").then(setMeetings).catch((err) => setError(err.message));
  }, []);

  const loadFriends = useCallback(() => {
    api("/friends")
      .then((data) => setFriends(data.friends))
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    loadMeetings();
    loadFriends();
  }, [loadMeetings, loadFriends]);

  const handleEvent = useCallback(
    (msg) => {
      if (msg.type === "meeting_invite") loadMeetings();
      if (msg.type === "friend_accepted") loadFriends();
    },
    [loadMeetings, loadFriends]
  );
  useRealtime(handleEvent);

  useEffect(() => {
    const term = query.trim();
    if (!term) {
      setResults([]);
      return;
    }
    const timer = setTimeout(() => {
      api(`/users/search?q=${encodeURIComponent(term)}`)
        .then(setResults)
        .catch((err) => setError(err.message));
    }, 300);
    return () => clearTimeout(timer);
  }, [query]);

  function isInvited(id) {
    return invitees.some((u) => u.id === id);
  }

  function addInvitee(user) {
    setInvitees((items) =>
      items.some((u) => u.id === user.id)
        ? items
        : [...items, { id: user.id, display_name: user.display_name, username: user.username }]
    );
  }

  function removeInvitee(id) {
    setInvitees((items) => items.filter((u) => u.id !== id));
  }

  function toggleFriend(friend) {
    if (isInvited(friend.id)) removeInvitee(friend.id);
    else addInvitee(friend);
  }

  async function createMeeting(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const meeting = await api("/meetings", {
        method: "POST",
        body: {
          title,
          scheduled_start: start ? new Date(start).toISOString() : null,
          invitee_ids: invitees.map((u) => u.id),
        },
      });
      setTitle("");
      setStart("");
      setInvitees([]);
      setQuery("");
      setResults([]);
      if (!start) {
        navigate(`/room/${meeting.code}`);
        return;
      }
      loadMeetings();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="dashboard">
      <PendingApprovals />
      <JoinByCode />

      <section className="card">
        <h2>Tạo cuộc họp</h2>
        <form className="stack" onSubmit={createMeeting}>
          <label>
            Tiêu đề
            <input value={title} onChange={(e) => setTitle(e.target.value)} required maxLength={200} />
          </label>
          <label>
            Lịch họp (để trống nếu họp ngay)
            <input type="datetime-local" value={start} onChange={(e) => setStart(e.target.value)} />
          </label>

          <div className="stack">
            <div className="muted">Người được mời ({invitees.length})</div>
            {invitees.length === 0 && <div className="muted">Chưa mời ai. Tìm người bên dưới hoặc chọn bạn bè.</div>}
            <div className="chips">
              {invitees.map((u) => (
                <span key={u.id} className="chip active">
                  {u.display_name}
                  <button type="button" className="chip-remove" onClick={() => removeInvitee(u.id)}>
                    ×
                  </button>
                </span>
              ))}
            </div>
          </div>

          <div className="stack">
            <label>
              Tìm người để mời (tên hiển thị hoặc tên đăng nhập)
              <input
                placeholder="Ví dụ: Nguyễn, minh..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
              />
            </label>
            {query.trim() && results.length === 0 && <div className="muted">Không tìm thấy người dùng phù hợp.</div>}
            <ul className="list">
              {results.map((u) => (
                <li key={u.id} className="list-item">
                  <div>
                    <div className="strong">{u.display_name}</div>
                    <div className="muted">
                      @{u.username}
                      {u.relation === "friends" && " · Bạn bè"}
                    </div>
                  </div>
                  {isInvited(u.id) ? (
                    <button type="button" className="ghost" onClick={() => removeInvitee(u.id)}>
                      Bỏ mời
                    </button>
                  ) : (
                    <button type="button" onClick={() => addInvitee(u)}>
                      Mời
                    </button>
                  )}
                </li>
              ))}
            </ul>
          </div>

          {friends.length > 0 && (
            <div className="stack">
              <div className="muted">Chọn nhanh từ bạn bè</div>
              <div className="chips">
                {friends.map((f) => (
                  <label key={f.id} className={isInvited(f.id) ? "chip active" : "chip"}>
                    <input type="checkbox" checked={isInvited(f.id)} onChange={() => toggleFriend(f)} />
                    {f.display_name}
                  </label>
                ))}
              </div>
            </div>
          )}

          {error && <div className="error">{error}</div>}
          <button type="submit" disabled={busy}>
            {start ? "Lên lịch" : "Họp ngay"}
          </button>
        </form>
      </section>

      <section className="card">
        <h2>Cuộc họp của bạn</h2>
        {meetings.length === 0 && <div className="muted">Chưa có cuộc họp nào.</div>}
        <ul className="list">
          {meetings.map((m) => (
            <li key={m.id} className="list-item">
              <div>
                <div className="strong">{m.title}</div>
                <div className="muted">
                  {formatTime(m.scheduled_start)} · Tổ chức: {m.host.display_name}
                </div>
                <div className="muted">Mã phòng: <span className="code-chip">{m.code}</span></div>
                {!m.is_active && <div className="muted">Đã kết thúc</div>}
              </div>
              {m.is_active && (
                <Link className="button-link" to={`/room/${m.code}`}>
                  Tham gia
                </Link>
              )}
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

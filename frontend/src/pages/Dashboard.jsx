import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";
import { useRealtime } from "../lib/realtime.js";
import JoinByCode from "../components/JoinByCode.jsx";
import PendingApprovals from "../components/PendingApprovals.jsx";

const WEEKDAYS = [
  { value: 0, label: "T2" },
  { value: 1, label: "T3" },
  { value: 2, label: "T4" },
  { value: 3, label: "T5" },
  { value: 4, label: "T6" },
  { value: 5, label: "T7" },
  { value: 6, label: "CN" },
];

function formatTime(value) {
  return value ? new Date(value).toLocaleString("vi-VN") : "Không hẹn giờ";
}

function weekdayLabel(days) {
  return WEEKDAYS.filter((d) => days.includes(d.value))
    .map((d) => d.label)
    .join(", ");
}

export default function Dashboard() {
  const navigate = useNavigate();
  const { user } = useAuth();
  const [meetings, setMeetings] = useState([]);
  const [series, setSeries] = useState([]);
  const [friends, setFriends] = useState([]);
  const [invitees, setInvitees] = useState([]);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [title, setTitle] = useState("");
  const [start, setStart] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const [seriesTitle, setSeriesTitle] = useState("");
  const [seriesDays, setSeriesDays] = useState([]);
  const [seriesTime, setSeriesTime] = useState("08:00");
  const [seriesStart, setSeriesStart] = useState("");
  const [seriesEnd, setSeriesEnd] = useState("");
  const [seriesBusy, setSeriesBusy] = useState(false);
  const [seriesError, setSeriesError] = useState("");

  const loadMeetings = useCallback(() => {
    api("/meetings").then(setMeetings).catch((err) => setError(err.message));
  }, []);

  const loadSeries = useCallback(() => {
    api("/series").then(setSeries).catch((err) => setSeriesError(err.message));
  }, []);

  const loadFriends = useCallback(() => {
    api("/friends")
      .then((data) => setFriends(data.friends))
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    loadMeetings();
    loadSeries();
    loadFriends();
  }, [loadMeetings, loadSeries, loadFriends]);

  const handleEvent = useCallback(
    (msg) => {
      if (msg.type === "meeting_invite") {
        loadMeetings();
        loadSeries();
      }
      if (msg.type === "friend_accepted") loadFriends();
    },
    [loadMeetings, loadSeries, loadFriends]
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

  function toggleSeriesDay(value) {
    setSeriesDays((days) =>
      days.includes(value) ? days.filter((d) => d !== value) : [...days, value].sort((a, b) => a - b)
    );
  }

  async function createSeries(e) {
    e.preventDefault();
    setSeriesError("");
    if (seriesDays.length === 0) {
      setSeriesError("Chọn ít nhất một ngày trong tuần");
      return;
    }
    setSeriesBusy(true);
    try {
      await api("/series", {
        method: "POST",
        body: {
          title: seriesTitle,
          weekdays: seriesDays,
          start_time: seriesTime,
          start_date: seriesStart,
          end_date: seriesEnd || null,
          invitee_ids: invitees.map((u) => u.id),
        },
      });
      setSeriesTitle("");
      setSeriesDays([]);
      setSeriesStart("");
      setSeriesEnd("");
      loadSeries();
      loadMeetings();
    } catch (err) {
      setSeriesError(err.message);
    } finally {
      setSeriesBusy(false);
    }
  }

  async function cancelSeries(item) {
    if (!window.confirm(`Hủy lịch định kỳ "${item.title}"? Các buổi họp chưa diễn ra sẽ bị xóa.`)) return;
    setSeriesError("");
    try {
      await api(`/series/${item.id}`, { method: "DELETE" });
      loadSeries();
      loadMeetings();
    } catch (err) {
      setSeriesError(err.message);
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
        <h2>Lịch họp định kỳ</h2>
        <p className="muted">
          Người được mời lấy từ danh sách ở mục "Tạo cuộc họp" phía trên ({invitees.length} người). Hệ thống tự tạo
          các buổi họp trong 8 tuần tới và gửi nhắc trước giờ họp.
        </p>
        <form className="stack" onSubmit={createSeries}>
          <label>
            Tên cuộc họp
            <input value={seriesTitle} onChange={(e) => setSeriesTitle(e.target.value)} required maxLength={200} />
          </label>
          <div className="stack">
            <div className="muted">Lặp vào các ngày</div>
            <div className="chips">
              {WEEKDAYS.map((d) => (
                <label key={d.value} className={seriesDays.includes(d.value) ? "chip active" : "chip"}>
                  <input
                    type="checkbox"
                    checked={seriesDays.includes(d.value)}
                    onChange={() => toggleSeriesDay(d.value)}
                  />
                  {d.label}
                </label>
              ))}
            </div>
          </div>
          <div className="grid-2">
            <label>
              Giờ bắt đầu
              <input type="time" value={seriesTime} onChange={(e) => setSeriesTime(e.target.value)} required />
            </label>
            <label>
              Từ ngày
              <input type="date" value={seriesStart} onChange={(e) => setSeriesStart(e.target.value)} required />
            </label>
            <label>
              Đến ngày (để trống nếu không có hạn)
              <input type="date" value={seriesEnd} min={seriesStart || undefined} onChange={(e) => setSeriesEnd(e.target.value)} />
            </label>
          </div>
          {seriesError && <div className="error">{seriesError}</div>}
          <button type="submit" disabled={seriesBusy}>
            Tạo lịch định kỳ
          </button>
        </form>

        <ul className="list">
          {series.length === 0 && <li className="muted">Chưa có lịch định kỳ nào.</li>}
          {series.map((item) => (
            <li key={item.id} className="list-item">
              <div>
                <div className="strong">{item.title}</div>
                <div className="muted">
                  {weekdayLabel(item.weekdays)} · {item.start_time} · Tổ chức: {item.host.display_name}
                </div>
                <div className="muted">
                  {item.next_start ? `Buổi tiếp theo: ${formatTime(item.next_start)}` : "Không còn buổi họp nào sắp tới"}
                  {item.end_date ? ` · Kết thúc ${item.end_date}` : ""}
                </div>
              </div>
              <div className="row-actions">
                {item.next_meeting_code && (
                  <Link className="button-link" to={`/room/${item.next_meeting_code}`}>
                    Tham gia
                  </Link>
                )}
                {item.host.id === user?.id && (
                  <button className="ghost" onClick={() => cancelSeries(item)}>
                    Hủy lịch
                  </button>
                )}
              </div>
            </li>
          ))}
        </ul>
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
              <div className="row-actions">
                <Link className="button-link ghost" to={`/meetings/${m.code}/minutes`}>
                  Biên bản
                </Link>
                {m.is_active && (
                  <Link className="button-link" to={`/room/${m.code}`}>
                    Tham gia
                  </Link>
                )}
              </div>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

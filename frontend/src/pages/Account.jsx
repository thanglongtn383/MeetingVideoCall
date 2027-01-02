import { useEffect, useState } from "react";
import { useAuth } from "../lib/auth.jsx";
import { api } from "../lib/api.js";
import { formatDateTime } from "../lib/format.js";

const EMPTY_FORM = { current_password: "", new_password: "", confirm: "" };

export default function Account() {
  const { user } = useAuth();
  const [form, setForm] = useState(EMPTY_FORM);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [logs, setLogs] = useState([]);
  const [logsError, setLogsError] = useState("");

  useEffect(() => {
    api("/auth/login-logs?limit=50")
      .then(setLogs)
      .catch((err) => setLogsError(err.message));
  }, []);

  const [sessions, setSessions] = useState([]);
  const [sessionsError, setSessionsError] = useState("");

  function loadSessions() {
    api("/auth/sessions")
      .then(setSessions)
      .catch((err) => setSessionsError(err.message));
  }

  useEffect(() => {
    loadSessions();
  }, []);

  async function signOutDevice(id) {
    setSessionsError("");
    try {
      await api(`/auth/sessions/${id}`, { method: "DELETE" });
    } catch (err) {
      setSessionsError(err.message);
    }
    loadSessions();
  }

  async function signOutOthers() {
    if (!window.confirm("Đăng xuất tất cả thiết bị khác?")) return;
    setSessionsError("");
    for (const row of sessions.filter((s) => !s.current)) {
      try {
        await api(`/auth/sessions/${row.id}`, { method: "DELETE" });
      } catch (err) {
        setSessionsError(err.message);
      }
    }
    loadSessions();
  }

  function update(e) {
    setForm({ ...form, [e.target.name]: e.target.value });
  }

  async function submit(e) {
    e.preventDefault();
    setMessage("");
    setError("");
    if (form.new_password !== form.confirm) {
      setError("Mật khẩu mới và phần xác nhận không khớp.");
      return;
    }
    setBusy(true);
    try {
      await api("/auth/change-password", {
        method: "POST",
        body: { current_password: form.current_password, new_password: form.new_password },
      });
      setForm(EMPTY_FORM);
      setMessage("Đã đổi mật khẩu.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="narrow">
      <div className="card">
        <h1>Tài khoản</h1>
        <p className="muted">Tên đăng nhập: <strong>{user?.username}</strong></p>
        <p className="muted">Tên hiển thị: <strong>{user?.display_name}</strong></p>
        <p className="muted">Số điện thoại: <strong>{user?.phone || "—"}</strong></p>
        <p className="muted">Phòng ban / cơ quan: <strong>{user?.unit?.name || "—"}</strong></p>
        {user?.is_unit_head && <p className="muted">Vai trò: <strong>Trưởng phòng</strong></p>}
      </div>

      <form className="card stack" onSubmit={submit}>
        <h2>Đổi mật khẩu</h2>
        <label>
          Mật khẩu hiện tại
          <input type="password" name="current_password" value={form.current_password} onChange={update} required autoComplete="current-password" />
        </label>
        <label>
          Mật khẩu mới (tối thiểu 8 ký tự)
          <input type="password" name="new_password" value={form.new_password} onChange={update} required minLength={8} autoComplete="new-password" />
        </label>
        <label>
          Nhập lại mật khẩu mới
          <input type="password" name="confirm" value={form.confirm} onChange={update} required minLength={8} autoComplete="new-password" />
        </label>
        {error && <div className="error">{error}</div>}
        {message && <div className="notice-inline">{message}</div>}
        <div>
          <button type="submit" disabled={busy}>
            {busy ? "Đang lưu..." : "Đổi mật khẩu"}
          </button>
        </div>
      </form>

      <div className="card">
        <h2>Thiết bị đăng nhập</h2>
        <p className="muted">
          Các thiết bị đang dùng tài khoản này. Khi vượt quá số thiết bị cho phép, thiết bị đăng nhập lâu nhất sẽ tự động bị đăng xuất.
        </p>
        {sessionsError && <div className="error">{sessionsError}</div>}
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Thiết bị</th>
                <th>Địa chỉ IP</th>
                <th>Đăng nhập lúc</th>
                <th>Hoạt động gần nhất</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {sessions.map((s) => (
                <tr key={s.id}>
                  <td data-label="Thiết bị">
                    {s.device} {s.current && <span className="badge ok">Thiết bị này</span>}
                  </td>
                  <td data-label="Địa chỉ IP">{s.ip_address || "—"}</td>
                  <td data-label="Đăng nhập lúc">{formatDateTime(s.created_at)}</td>
                  <td data-label="Hoạt động gần nhất">{formatDateTime(s.last_seen_at)}</td>
                  <td data-label="Thao tác">
                    {!s.current && (
                      <button className="small ghost" onClick={() => signOutDevice(s.id)}>
                        Đăng xuất
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        {sessions.some((s) => !s.current) && (
          <div className="row">
            <button className="ghost" onClick={signOutOthers}>
              Đăng xuất tất cả thiết bị khác
            </button>
          </div>
        )}
      </div>

      <div className="card">
        <h2>Nhật ký đăng nhập của bạn</h2>
        <p className="muted">Hiển thị 50 lần đăng nhập gần nhất. Nếu thấy lần đăng nhập lạ, hãy đổi mật khẩu và báo quản trị viên.</p>
        {logsError && <div className="error">{logsError}</div>}
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Thời gian</th>
                <th>Kết quả</th>
                <th>Ghi chú</th>
                <th>Địa chỉ IP</th>
                <th>Trình duyệt</th>
              </tr>
            </thead>
            <tbody>
              {logs.map((r) => (
                <tr key={r.id}>
                  <td data-label="Thời gian">{formatDateTime(r.created_at)}</td>
                  <td data-label="Kết quả">
                    <span className={`badge ${r.success ? "ok" : "bad"}`}>{r.success ? "Thành công" : "Thất bại"}</span>
                  </td>
                  <td data-label="Ghi chú">{r.reason || "—"}</td>
                  <td data-label="Địa chỉ IP">{r.ip_address || "—"}</td>
                  <td data-label="Trình duyệt" className="truncate">{r.user_agent || "—"}</td>
                </tr>
              ))}
              {logs.length === 0 && !logsError && (
                <tr>
                  <td colSpan={5} className="muted">Chưa có nhật ký.</td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

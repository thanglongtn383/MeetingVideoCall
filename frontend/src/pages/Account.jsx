import { useState } from "react";
import { useAuth } from "../lib/auth.jsx";
import { api } from "../lib/api.js";

const EMPTY_FORM = { current_password: "", new_password: "", confirm: "" };

export default function Account() {
  const { user } = useAuth();
  const [form, setForm] = useState(EMPTY_FORM);
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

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
    </div>
  );
}

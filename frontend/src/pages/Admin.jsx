import { useCallback, useEffect, useState } from "react";
import { useAuth } from "../lib/auth.jsx";
import { api } from "../lib/api.js";

const EMPTY_FORM = { username: "", display_name: "", password: "", is_admin: false };

export default function Admin() {
  const { user: me } = useAuth();
  const [users, setUsers] = useState([]);
  const [form, setForm] = useState(EMPTY_FORM);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      setUsers(await api("/admin/users"));
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  function update(e) {
    const { name, type, checked, value } = e.target;
    setForm({ ...form, [name]: type === "checkbox" ? checked : value });
  }

  async function createUser(e) {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const created = await api("/admin/users", { method: "POST", body: form });
      setForm(EMPTY_FORM);
      setNotice(`Đã tạo tài khoản ${created.username}.`);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function patchUser(target, changes, successText) {
    setError("");
    setNotice("");
    try {
      await api(`/admin/users/${target.id}`, { method: "PATCH", body: changes });
      setNotice(successText);
      await load();
    } catch (err) {
      setError(err.message);
    }
  }

  function toggleActive(target) {
    const next = !target.is_active;
    patchUser(target, { is_active: next }, next ? `Đã mở khóa ${target.username}.` : `Đã khóa ${target.username}.`);
  }

  function toggleAdmin(target) {
    const next = !target.is_admin;
    patchUser(target, { is_admin: next }, next ? `Đã cấp quyền quản trị cho ${target.username}.` : `Đã gỡ quyền quản trị của ${target.username}.`);
  }

  function resetPassword(target) {
    const password = window.prompt(`Mật khẩu mới cho ${target.username} (tối thiểu 8 ký tự):`);
    if (password === null) return;
    if (password.length < 8) {
      setError("Mật khẩu mới phải có tối thiểu 8 ký tự.");
      return;
    }
    patchUser(target, { password }, `Đã đặt lại mật khẩu cho ${target.username}.`);
  }

  return (
    <div className="stack admin">
      <form className="card stack narrow-form" onSubmit={createUser}>
        <h2>Tạo tài khoản</h2>
        <label>
          Tên đăng nhập
          <input name="username" value={form.username} onChange={update} required minLength={3} maxLength={50} />
        </label>
        <label>
          Tên hiển thị
          <input name="display_name" value={form.display_name} onChange={update} required maxLength={100} />
        </label>
        <label>
          Mật khẩu ban đầu (tối thiểu 8 ký tự)
          <input type="password" name="password" value={form.password} onChange={update} required minLength={8} autoComplete="new-password" />
        </label>
        <label className="checkbox-row">
          <input type="checkbox" name="is_admin" checked={form.is_admin} onChange={update} />
          Là quản trị viên
        </label>
        <div>
          <button type="submit" disabled={busy}>
            {busy ? "Đang tạo..." : "Tạo tài khoản"}
          </button>
        </div>
      </form>

      {error && <div className="error">{error}</div>}
      {notice && <div className="notice-inline">{notice}</div>}

      <div className="card">
        <h2>Người dùng ({users.length})</h2>
        <div className="table-scroll">
          <table className="admin-table">
            <thead>
              <tr>
                <th>Tên đăng nhập</th>
                <th>Tên hiển thị</th>
                <th>Trạng thái</th>
                <th>Vai trò</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {users.map((u) => {
                const isSelf = u.id === me?.id;
                return (
                  <tr key={u.id}>
                    <td>{u.username}</td>
                    <td>{u.display_name}</td>
                    <td>{u.is_active ? "Đang hoạt động" : "Đã khóa"}</td>
                    <td>{u.is_admin ? "Quản trị viên" : "Người dùng"}</td>
                    <td>
                      <div className="admin-actions">
                        <button
                          className="small ghost"
                          disabled={isSelf}
                          title={isSelf ? "Không thể tự khóa chính mình" : undefined}
                          onClick={() => toggleActive(u)}
                        >
                          {u.is_active ? "Khóa" : "Mở khóa"}
                        </button>
                        <button
                          className="small ghost"
                          disabled={isSelf}
                          title={isSelf ? "Không thể tự gỡ quyền của chính mình" : undefined}
                          onClick={() => toggleAdmin(u)}
                        >
                          {u.is_admin ? "Gỡ quyền QT" : "Cấp quyền QT"}
                        </button>
                        <button className="small" onClick={() => resetPassword(u)}>
                          Đặt lại mật khẩu
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}

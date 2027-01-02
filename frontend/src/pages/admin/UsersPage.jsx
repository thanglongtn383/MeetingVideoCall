import { useCallback, useEffect, useMemo, useState } from "react";
import { useAuth } from "../../lib/auth.jsx";
import { api } from "../../lib/api.js";
import { unitOptions } from "../../lib/org.js";
import { formatDateTime } from "../../lib/format.js";
import Modal from "../../components/Modal.jsx";

const EMPTY_FORM = {
  username: "",
  display_name: "",
  password: "",
  phone: "",
  unit_id: "",
  is_admin: false,
  is_unit_head: false,
};

function statusText(u) {
  if (u.approval_status === "pending") return "Chờ duyệt";
  if (u.approval_status === "rejected") return "Đã từ chối";
  return u.is_active ? "Đang hoạt động" : "Đã khóa";
}

function roleText(u) {
  if (u.is_admin) return "Quản trị viên";
  if (u.is_unit_head) return "Trưởng phòng";
  return "Người dùng";
}

export default function UsersPage() {
  const { user: me } = useAuth();
  const [users, setUsers] = useState([]);
  const [units, setUnits] = useState([]);
  const [search, setSearch] = useState("");
  const [form, setForm] = useState(EMPTY_FORM);
  const [editing, setEditing] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const options = useMemo(() => unitOptions(units), [units]);

  const load = useCallback(async () => {
    try {
      const [rows, orgs] = await Promise.all([api("/admin/users"), api("/admin/org")]);
      setUsers(rows);
      setUnits(orgs);
    } catch (err) {
      setError(err.message);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const term = search.trim().toLowerCase();
  const visible = term
    ? users.filter((u) =>
        [u.username, u.display_name, u.phone || "", u.unit_name || ""].some((v) => v.toLowerCase().includes(term))
      )
    : users;

  function updateForm(e) {
    const { name, type, checked, value } = e.target;
    setForm((current) => ({ ...current, [name]: type === "checkbox" ? checked : value }));
  }

  async function createUser(e) {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const created = await api("/admin/users", {
        method: "POST",
        body: { ...form, phone: form.phone.trim(), unit_id: Number(form.unit_id) },
      });
      setForm(EMPTY_FORM);
      setNotice(`Đã tạo tài khoản ${created.username}.`);
      await load();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function patch(target, changes, successText) {
    setError("");
    setNotice("");
    try {
      await api(`/admin/users/${target.id}`, { method: "PATCH", body: changes });
      setNotice(successText);
      await load();
      return true;
    } catch (err) {
      setError(err.message);
      return false;
    }
  }

  async function signOutAll(target) {
    if (!window.confirm(`Đăng xuất mọi thiết bị đang dùng tài khoản ${target.username}?`)) return;
    setError("");
    setNotice("");
    try {
      await api(`/admin/users/${target.id}/revoke-sessions`, { method: "POST" });
      setNotice(`Đã đăng xuất mọi thiết bị của ${target.username}.`);
    } catch (err) {
      setError(err.message);
    }
  }

  function toggleActive(target) {
    const next = !target.is_active;
    patch(target, { is_active: next }, next ? `Đã mở khóa ${target.username}.` : `Đã khóa ${target.username}.`);
  }

  function openEdit(target) {
    setError("");
    setEditing({
      user: target,
      form: {
        display_name: target.display_name,
        phone: target.phone || "",
        unit_id: target.unit_id ? String(target.unit_id) : "",
        is_admin: target.is_admin,
        is_unit_head: target.is_unit_head,
        is_active: target.is_active,
        password: "",
      },
    });
  }

  function updateEdit(e) {
    const { name, type, checked, value } = e.target;
    setEditing((current) => ({
      ...current,
      form: { ...current.form, [name]: type === "checkbox" ? checked : value },
    }));
  }

  async function saveEdit(e) {
    e.preventDefault();
    const { user: target, form: f } = editing;
    const changes = {
      display_name: f.display_name.trim(),
      phone: f.phone.trim(),
      is_admin: f.is_admin,
      is_unit_head: f.is_unit_head,
      is_active: f.is_active,
    };
    if (f.unit_id) changes.unit_id = Number(f.unit_id);
    if (f.password) {
      if (f.password.length < 8) {
        setError("Mật khẩu mới phải có tối thiểu 8 ký tự.");
        return;
      }
      changes.password = f.password;
    }
    const ok = await patch(target, changes, `Đã cập nhật ${target.username}.`);
    if (ok) setEditing(null);
  }

  const isSelf = (u) => u.id === me?.id;

  return (
    <div className="stack">
      <form className="card stack narrow-form" onSubmit={createUser}>
        <h2>Tạo tài khoản</h2>
        <label>
          Tên đăng nhập
          <input name="username" value={form.username} onChange={updateForm} required minLength={3} maxLength={50} />
        </label>
        <label>
          Tên hiển thị
          <input name="display_name" value={form.display_name} onChange={updateForm} required maxLength={100} />
        </label>
        <label>
          Số điện thoại
          <input name="phone" value={form.phone} onChange={updateForm} required inputMode="tel" maxLength={16} />
        </label>
        <label>
          Phòng ban / cơ quan
          <select name="unit_id" value={form.unit_id} onChange={updateForm} required>
            <option value="">— Chọn đơn vị —</option>
            {options.map((o) => (
              <option key={o.id} value={o.id}>
                {o.label}
              </option>
            ))}
          </select>
        </label>
        <label>
          Mật khẩu ban đầu (tối thiểu 8 ký tự)
          <input type="password" name="password" value={form.password} onChange={updateForm} required minLength={8} autoComplete="new-password" />
        </label>
        <label className="checkbox-row">
          <input type="checkbox" name="is_unit_head" checked={form.is_unit_head} onChange={updateForm} />
          Là trưởng phòng (phê duyệt người ngoài danh sách mời)
        </label>
        <label className="checkbox-row">
          <input type="checkbox" name="is_admin" checked={form.is_admin} onChange={updateForm} />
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
        <div className="card-head">
          <h2>Người dùng ({visible.length}/{users.length})</h2>
          <input
            className="search-input"
            placeholder="Tìm theo tên, tài khoản, SĐT, đơn vị..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Tài khoản</th>
                <th>Họ tên</th>
                <th>Số điện thoại</th>
                <th>Đơn vị</th>
                <th>Vai trò</th>
                <th>Trạng thái</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {visible.map((u) => (
                <tr key={u.id}>
                  <td data-label="Tài khoản">{u.username}</td>
                  <td data-label="Họ tên">{u.display_name}</td>
                  <td data-label="Số điện thoại">{u.phone || "—"}</td>
                  <td data-label="Đơn vị">{u.unit_name || "—"}</td>
                  <td data-label="Vai trò">{roleText(u)}</td>
                  <td data-label="Trạng thái">
                    <span className={`badge ${u.approval_status === "approved" && u.is_active ? "ok" : "warn"}`}>
                      {statusText(u)}
                    </span>
                  </td>
                  <td data-label="Thao tác">
                    <div className="admin-actions">
                      <button className="small" onClick={() => openEdit(u)}>
                        Sửa
                      </button>
                      <button className="small ghost" onClick={() => signOutAll(u)}>
                        Đăng xuất thiết bị
                      </button>
                      {u.approval_status === "approved" && (
                        <button
                          className="small ghost"
                          disabled={isSelf(u)}
                          title={isSelf(u) ? "Không thể tự khóa chính mình" : undefined}
                          onClick={() => toggleActive(u)}
                        >
                          {u.is_active ? "Khóa" : "Mở khóa"}
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
              {visible.length === 0 && (
                <tr>
                  <td colSpan={7} className="muted">
                    Không có tài khoản phù hợp.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {editing && (
        <Modal
          title={`Sửa tài khoản ${editing.user.username}`}
          onClose={() => setEditing(null)}
          footer={
            <>
              <button type="button" className="ghost" onClick={() => setEditing(null)}>
                Hủy
              </button>
              <button type="submit" form="edit-user-form">
                Lưu thay đổi
              </button>
            </>
          }
        >
          <form id="edit-user-form" className="stack" onSubmit={saveEdit}>
            <label>
              Tên hiển thị
              <input name="display_name" value={editing.form.display_name} onChange={updateEdit} required maxLength={100} />
            </label>
            <label>
              Số điện thoại
              <input name="phone" value={editing.form.phone} onChange={updateEdit} required inputMode="tel" maxLength={16} />
            </label>
            <label>
              Phòng ban / cơ quan
              <select name="unit_id" value={editing.form.unit_id} onChange={updateEdit} required>
                <option value="">— Chọn đơn vị —</option>
                {options.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <label className="checkbox-row">
              <input
                type="checkbox"
                name="is_unit_head"
                checked={editing.form.is_unit_head}
                onChange={updateEdit}
              />
              Là trưởng phòng
            </label>
            <label className="checkbox-row">
              <input
                type="checkbox"
                name="is_admin"
                checked={editing.form.is_admin}
                onChange={updateEdit}
                disabled={isSelf(editing.user)}
              />
              Là quản trị viên
            </label>
            <label className="checkbox-row">
              <input
                type="checkbox"
                name="is_active"
                checked={editing.form.is_active}
                onChange={updateEdit}
                disabled={isSelf(editing.user)}
              />
              Tài khoản đang hoạt động
            </label>
            <label>
              Mật khẩu mới (để trống nếu không đổi)
              <input
                type="password"
                name="password"
                value={editing.form.password}
                onChange={updateEdit}
                autoComplete="new-password"
                minLength={0}
              />
            </label>
            <div className="muted">Đăng ký lúc: {formatDateTime(editing.user.created_at)}</div>
          </form>
        </Modal>
      )}
    </div>
  );
}

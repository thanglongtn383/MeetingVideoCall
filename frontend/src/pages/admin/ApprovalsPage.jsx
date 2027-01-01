import { useCallback, useEffect, useState } from "react";
import { api } from "../../lib/api.js";
import { formatDateTime } from "../../lib/format.js";
import { useRealtime } from "../../lib/realtime.js";

export default function ApprovalsPage() {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(() => {
    api("/admin/registrations")
      .then(setRows)
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleEvent = useCallback(
    (msg) => {
      if (msg.type === "registration_pending") load();
    },
    [load]
  );
  useRealtime(handleEvent);

  async function decide(user, action) {
    setError("");
    setNotice("");
    try {
      await api(`/admin/users/${user.id}/${action}`, { method: "POST" });
      setNotice(action === "approve" ? `Đã duyệt tài khoản ${user.username}.` : `Đã từ chối tài khoản ${user.username}.`);
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="card">
      <h2>Đăng ký chờ phê duyệt ({rows.length})</h2>
      {error && <div className="error">{error}</div>}
      {notice && <div className="notice-inline">{notice}</div>}
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th>Họ tên</th>
              <th>Tài khoản</th>
              <th>Số điện thoại</th>
              <th>Phòng ban / cơ quan</th>
              <th>Thời gian đăng ký</th>
              <th>Thao tác</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((u) => (
              <tr key={u.id}>
                <td data-label="Họ tên">{u.display_name}</td>
                <td data-label="Tài khoản">{u.username}</td>
                <td data-label="Số điện thoại">{u.phone || "—"}</td>
                <td data-label="Đơn vị">{u.unit_name || "—"}</td>
                <td data-label="Thời gian">{formatDateTime(u.created_at)}</td>
                <td data-label="Thao tác">
                  <div className="admin-actions">
                    <button className="small" onClick={() => decide(u, "approve")}>
                      Duyệt
                    </button>
                    <button className="small ghost" onClick={() => decide(u, "reject")}>
                      Từ chối
                    </button>
                  </div>
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={6} className="muted">
                  Không có đăng ký nào đang chờ.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

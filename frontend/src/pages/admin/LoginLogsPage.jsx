import { useCallback, useEffect, useState } from "react";
import { api } from "../../lib/api.js";
import { formatDateTime } from "../../lib/format.js";

export default function LoginLogsPage() {
  const [rows, setRows] = useState([]);
  const [username, setUsername] = useState("");
  const [result, setResult] = useState("all");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const load = useCallback(() => {
    const params = new URLSearchParams({ limit: "300" });
    if (username.trim()) params.set("username", username.trim());
    if (result !== "all") params.set("success", result);
    setLoading(true);
    api(`/admin/login-logs?${params.toString()}`)
      .then((data) => {
        setRows(data);
        setError("");
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [username, result]);

  useEffect(() => {
    const timer = setTimeout(load, 250);
    return () => clearTimeout(timer);
  }, [load]);

  return (
    <div className="card">
      <div className="card-head">
        <h2>Nhật ký đăng nhập</h2>
        <button className="ghost small" onClick={load} disabled={loading}>
          Làm mới
        </button>
      </div>
      <div className="toolbar">
        <input
          placeholder="Lọc theo tên đăng nhập..."
          value={username}
          onChange={(e) => setUsername(e.target.value)}
        />
        <select value={result} onChange={(e) => setResult(e.target.value)}>
          <option value="all">Tất cả kết quả</option>
          <option value="true">Thành công</option>
          <option value="false">Thất bại</option>
        </select>
      </div>
      {error && <div className="error">{error}</div>}
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th>Thời gian</th>
              <th>Tài khoản</th>
              <th>Kết quả</th>
              <th>Ghi chú</th>
              <th>Địa chỉ IP</th>
              <th>Trình duyệt</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => (
              <tr key={r.id}>
                <td data-label="Thời gian">{formatDateTime(r.created_at)}</td>
                <td data-label="Tài khoản">{r.username}</td>
                <td data-label="Kết quả">
                  <span className={`badge ${r.success ? "ok" : "bad"}`}>{r.success ? "Thành công" : "Thất bại"}</span>
                </td>
                <td data-label="Ghi chú">{r.reason || "—"}</td>
                <td data-label="Địa chỉ IP">{r.ip_address || "—"}</td>
                <td data-label="Trình duyệt" className="truncate">
                  {r.user_agent || "—"}
                </td>
              </tr>
            ))}
            {rows.length === 0 && (
              <tr>
                <td colSpan={6} className="muted">
                  Chưa có nhật ký phù hợp.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

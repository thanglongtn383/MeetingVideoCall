import { Fragment, useCallback, useEffect, useState } from "react";
import { ChevronDown, ChevronRight } from "lucide-react";
import { api } from "../../lib/api.js";
import { formatDateTime, formatDuration } from "../../lib/format.js";

function durationOf(p) {
  if (!p.left_at) return null;
  return (new Date(p.left_at) - new Date(p.joined_at)) / 1000;
}

export default function CallLogsPage() {
  const [rows, setRows] = useState([]);
  const [q, setQ] = useState("");
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [open, setOpen] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const load = useCallback(() => {
    const params = new URLSearchParams({ limit: "300" });
    if (q.trim()) params.set("q", q.trim());
    if (dateFrom) params.set("date_from", dateFrom);
    if (dateTo) params.set("date_to", dateTo);
    setLoading(true);
    api(`/admin/calls?${params.toString()}`)
      .then((data) => {
        setRows(data);
        setError("");
      })
      .catch((err) => setError(err.message))
      .finally(() => setLoading(false));
  }, [q, dateFrom, dateTo]);

  useEffect(() => {
    const timer = setTimeout(load, 250);
    return () => clearTimeout(timer);
  }, [load]);

  return (
    <div className="card">
      <div className="card-head">
        <h2>Nhật ký cuộc gọi và cuộc họp</h2>
        <button className="ghost small" onClick={load} disabled={loading}>
          Làm mới
        </button>
      </div>
      <div className="toolbar">
        <input
          placeholder="Tìm theo tiêu đề, mã phòng, người tổ chức..."
          value={q}
          onChange={(e) => setQ(e.target.value)}
        />
        <label className="date-field">
          Từ ngày
          <input type="date" value={dateFrom} onChange={(e) => setDateFrom(e.target.value)} />
        </label>
        <label className="date-field">
          Đến ngày
          <input type="date" value={dateTo} onChange={(e) => setDateTo(e.target.value)} />
        </label>
      </div>
      {error && <div className="error">{error}</div>}
      <div className="table-scroll">
        <table className="data-table">
          <thead>
            <tr>
              <th />
              <th>Tạo lúc</th>
              <th>Tiêu đề</th>
              <th>Mã phòng</th>
              <th>Người tổ chức</th>
              <th>Loại</th>
              <th>Trạng thái</th>
              <th>Người tham gia</th>
            </tr>
          </thead>
          <tbody>
            {rows.map((c) => {
              const expanded = open === c.id;
              return (
                <Fragment key={c.id}>
                  <tr className="clickable" onClick={() => setOpen(expanded ? null : c.id)}>
                    <td className="chevron-cell">{expanded ? <ChevronDown size={16} /> : <ChevronRight size={16} />}</td>
                    <td data-label="Tạo lúc">{formatDateTime(c.created_at)}</td>
                    <td data-label="Tiêu đề">{c.title}</td>
                    <td data-label="Mã phòng">{c.code}</td>
                    <td data-label="Người tổ chức">{c.host_name}</td>
                    <td data-label="Loại">{c.is_direct ? "Gọi trực tiếp" : "Cuộc họp"}</td>
                    <td data-label="Trạng thái">
                      <span className={`badge ${c.is_active ? "ok" : ""}`}>
                        {c.is_active ? "Đang diễn ra" : "Đã kết thúc"}
                      </span>
                    </td>
                    <td data-label="Người tham gia">{c.participants.length}</td>
                  </tr>
                  {expanded && (
                    <tr className="detail-row">
                      <td colSpan={8}>
                        {c.participants.length === 0 ? (
                          <div className="muted">Chưa có người tham gia nào.</div>
                        ) : (
                          <table className="inner-table">
                            <thead>
                              <tr>
                                <th>Người tham gia</th>
                                <th>Vào lúc</th>
                                <th>Rời lúc</th>
                                <th>Thời lượng</th>
                              </tr>
                            </thead>
                            <tbody>
                              {c.participants.map((p, idx) => {
                                const seconds = durationOf(p);
                                return (
                                  <tr key={`${p.user_id}-${idx}`}>
                                    <td>{p.name}</td>
                                    <td>{formatDateTime(p.joined_at)}</td>
                                    <td>{p.left_at ? formatDateTime(p.left_at) : "Đang ở trong phòng"}</td>
                                    <td>{seconds == null ? "—" : formatDuration(seconds)}</td>
                                  </tr>
                                );
                              })}
                            </tbody>
                          </table>
                        )}
                      </td>
                    </tr>
                  )}
                </Fragment>
              );
            })}
            {rows.length === 0 && (
              <tr>
                <td colSpan={8} className="muted">
                  Chưa có cuộc gọi hoặc cuộc họp phù hợp.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}

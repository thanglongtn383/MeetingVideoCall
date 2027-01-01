import { useCallback, useEffect, useState } from "react";
import { Download, Play, RefreshCw, Trash2 } from "lucide-react";
import { api, apiBlob } from "../lib/api.js";
import { formatDateTime, formatDuration, formatSize } from "../lib/format.js";
import Modal from "../components/Modal.jsx";

const STATUS_TEXT = {
  recording: "Đang ghi",
  finished: "Hoàn tất",
  interrupted: "Bị gián đoạn",
};

export default function Recordings() {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [playing, setPlaying] = useState(null);

  const load = useCallback(() => {
    api("/recordings")
      .then(setRows)
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const hasLive = rows.some((r) => r.status === "recording");
  useEffect(() => {
    if (!hasLive) return undefined;
    const timer = setInterval(load, 10000);
    return () => clearInterval(timer);
  }, [hasLive, load]);

  useEffect(() => {
    return () => {
      if (playing?.url) URL.revokeObjectURL(playing.url);
    };
  }, [playing]);

  async function view(rec) {
    setError("");
    try {
      const blob = await apiBlob(`/recordings/${rec.id}/file`);
      setPlaying({ title: rec.title, url: URL.createObjectURL(blob) });
    } catch (err) {
      setError(err.message);
    }
  }

  async function download(rec) {
    setError("");
    try {
      const blob = await apiBlob(`/recordings/${rec.id}/file`);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = rec.file_name;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (err) {
      setError(err.message);
    }
  }

  async function remove(rec) {
    if (!window.confirm(`Xóa bản ghi "${rec.title}"? Hành động này không thể hoàn tác.`)) return;
    setError("");
    setNotice("");
    try {
      await api(`/recordings/${rec.id}`, { method: "DELETE" });
      setNotice("Đã xóa bản ghi.");
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="stack">
      <div className="card">
        <div className="card-head">
          <h2>Video đã lưu ({rows.length})</h2>
          <button className="ghost small" onClick={load}>
            <RefreshCw size={15} /> Làm mới
          </button>
        </div>
        {error && <div className="error">{error}</div>}
        {notice && <div className="notice-inline">{notice}</div>}
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Tiêu đề</th>
                <th>Mã phòng</th>
                <th>Người ghi</th>
                <th>Bắt đầu</th>
                <th>Thời lượng</th>
                <th>Dung lượng</th>
                <th>Trạng thái</th>
                <th>Thao tác</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={r.id}>
                  <td data-label="Tiêu đề">{r.title}</td>
                  <td data-label="Mã phòng">{r.meeting_code}</td>
                  <td data-label="Người ghi">{r.started_by_name}</td>
                  <td data-label="Bắt đầu">{formatDateTime(r.started_at)}</td>
                  <td data-label="Thời lượng">{formatDuration(r.duration_seconds)}</td>
                  <td data-label="Dung lượng">{formatSize(r.size_bytes)}</td>
                  <td data-label="Trạng thái">
                    <span className={`badge ${r.status === "finished" ? "ok" : r.status === "recording" ? "live" : "warn"}`}>
                      {STATUS_TEXT[r.status] || r.status}
                    </span>
                  </td>
                  <td data-label="Thao tác">
                    <div className="admin-actions">
                      <button
                        className="small"
                        onClick={() => view(r)}
                        disabled={r.status === "recording" || r.size_bytes === 0}
                      >
                        <Play size={14} /> Xem
                      </button>
                      <button
                        className="small ghost"
                        onClick={() => download(r)}
                        disabled={r.status === "recording" || r.size_bytes === 0}
                      >
                        <Download size={14} /> Tải
                      </button>
                      <button
                        className="small danger"
                        onClick={() => remove(r)}
                        disabled={r.status === "recording"}
                      >
                        <Trash2 size={14} /> Xóa
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
              {rows.length === 0 && (
                <tr>
                  <td colSpan={8} className="muted">
                    Chưa có video nào. Trưởng phòng có thể bấm "Ghi hình" trong phòng họp.
                  </td>
                </tr>
              )}
            </tbody>
          </table>
        </div>
      </div>

      {playing && (
        <Modal title={playing.title} onClose={() => setPlaying(null)}>
          <video className="video-player" src={playing.url} controls autoPlay />
        </Modal>
      )}
    </div>
  );
}

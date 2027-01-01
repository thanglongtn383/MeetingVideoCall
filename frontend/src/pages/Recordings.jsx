import { useCallback, useEffect, useRef, useState } from "react";
import { Circle, Download, MonitorUp, Play, RefreshCw, Square, Trash2 } from "lucide-react";
import { api, apiBlob, apiUploadBlob } from "../lib/api.js";
import { formatDateTime, formatDuration, formatSize } from "../lib/format.js";
import { screenRecordingSupported, startScreenRecording } from "../lib/screenRecorder.js";
import Modal from "../components/Modal.jsx";
import Elapsed from "../components/Elapsed.jsx";

const STATUS_TEXT = {
  recording: "Đang ghi",
  finished: "Hoàn tất",
  interrupted: "Bị gián đoạn",
};

const KIND_TEXT = {
  screen: "Màn hình",
  meeting: "Cuộc họp",
};

export default function Recordings() {
  const [rows, setRows] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [playing, setPlaying] = useState(null);
  const [screenTitle, setScreenTitle] = useState("");
  const [screenActive, setScreenActive] = useState(false);
  const [screenSince, setScreenSince] = useState(null);
  const [screenBusy, setScreenBusy] = useState(false);
  const [retentionDays, setRetentionDays] = useState(0);
  const controllerRef = useRef(null);
  const sessionRef = useRef(null);

  const load = useCallback(() => {
    api("/recordings")
      .then(setRows)
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    load();
    api("/auth/options")
      .then((options) => setRetentionDays(options.recording_retention_days || 0))
      .catch(() => {});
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

  async function startScreen() {
    setError("");
    setNotice("");
    setScreenBusy(true);
    let resolveId;
    const idReady = new Promise((resolve) => {
      resolveId = resolve;
    });
    try {
      const controller = await startScreenRecording({
        onChunk: async (blob) => {
          const id = await idReady;
          await apiUploadBlob(`/recordings/${id}/chunks`, blob);
        },
        onError: (err) => setError(`Lỗi ghi hình: ${err.message}`),
        onEnded: () => finishScreen(),
      });
      let rec;
      try {
        const title = screenTitle.trim() || `Quay màn hình ${new Date().toLocaleString("vi-VN")}`;
        rec = await api("/screen-recordings", { method: "POST", body: { title } });
      } catch (err) {
        await controller.stop();
        throw err;
      }
      resolveId(rec.id);
      controllerRef.current = controller;
      sessionRef.current = { id: rec.id, startedAt: Date.now() };
      setScreenActive(true);
      setScreenSince(sessionRef.current.startedAt);
      setNotice("Đang quay màn hình. Không đóng hoặc chuyển trang này khi chưa bấm dừng.");
      load();
    } catch (err) {
      setError(err.name === "NotAllowedError" ? "Bạn chưa cho phép chia sẻ màn hình." : err.message);
    } finally {
      setScreenBusy(false);
    }
  }

  async function finishScreen() {
    const controller = controllerRef.current;
    const session = sessionRef.current;
    controllerRef.current = null;
    sessionRef.current = null;
    setScreenActive(false);
    setScreenSince(null);
    if (!controller || !session) return;
    setScreenBusy(true);
    try {
      await controller.stop();
      const duration = Math.round((Date.now() - session.startedAt) / 1000);
      await api(`/recordings/${session.id}/stop`, { method: "POST", body: { duration_seconds: duration } });
      setNotice("Đã lưu video quay màn hình. Chỉ bạn mới xem và xóa được video này.");
    } catch (err) {
      setError(err.message);
    } finally {
      setScreenBusy(false);
      load();
    }
  }

  useEffect(() => {
    return () => {
      finishScreen();
    };
  }, []);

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

  const supported = screenRecordingSupported();

  return (
    <div className="stack">
      <div className="card">
        <div className="card-head">
          <h2>Quay màn hình của bạn</h2>
        </div>
        <p className="muted">
          Ai cũng có thể quay màn hình của mình và lưu thành video. Video chỉ mình bạn xem và tải về được.
        </p>
        {supported ? (
          <div className="row">
            {!screenActive && (
              <input
                value={screenTitle}
                onChange={(e) => setScreenTitle(e.target.value)}
                placeholder="Tiêu đề video (không bắt buộc)"
                maxLength={200}
                disabled={screenBusy}
              />
            )}
            {screenActive ? (
              <>
                <span className="rec-badge">
                  <Circle size={10} fill="currentColor" /> REC <Elapsed since={screenSince} />
                </span>
                <button className="danger" onClick={finishScreen} disabled={screenBusy}>
                  <Square size={14} /> Dừng và lưu
                </button>
              </>
            ) : (
              <button onClick={startScreen} disabled={screenBusy}>
                <MonitorUp size={15} /> Bắt đầu quay màn hình
              </button>
            )}
          </div>
        ) : (
          <div className="muted">
            {window.isSecureContext
              ? "Trình duyệt này không hỗ trợ quay màn hình (thường gặp trên điện thoại). Hãy dùng máy tính với Chrome hoặc Edge."
              : "Trang đang mở bằng địa chỉ http không an toàn nên không quay được màn hình. Mở bằng localhost hoặc bật cờ unsafely-treat-insecure-origin-as-secure theo OFFLINE.md."}
          </div>
        )}
        {error && <div className="error">{error}</div>}
        {notice && <div className="notice-inline">{notice}</div>}
      </div>

      <div className="card">
        <div className="card-head">
          <h2>Video đã lưu ({rows.length})</h2>
          <button className="ghost small" onClick={load}>
            <RefreshCw size={15} /> Làm mới
          </button>
        </div>
        {retentionDays > 0 && (
          <p className="muted">Video tự động bị xóa sau {retentionDays} ngày kể từ lúc quay.</p>
        )}
        <div className="table-scroll">
          <table className="data-table">
            <thead>
              <tr>
                <th>Tiêu đề</th>
                <th>Loại</th>
                <th>Mã phòng</th>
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
                  <td data-label="Loại">{KIND_TEXT[r.kind] || r.kind}</td>
                  <td data-label="Mã phòng">{r.meeting_code ?? "—"}</td>
                  <td data-label="Bắt đầu">{formatDateTime(r.started_at)}</td>
                  <td data-label="Thời lượng">{formatDuration(r.duration_seconds)}</td>
                  <td data-label="Dung lượng">{formatSize(r.size_bytes)}</td>
                  <td data-label="Trạng thái">
                    <span className={`badge ${r.status === "finished" ? "ok" : r.status === "recording" ? "live" : "warn"}`}>
                      {STATUS_TEXT[r.status] || r.status}
                      {r.status === "recording" && (
                        <>
                          {" · "}
                          <Elapsed since={r.started_at} />
                        </>
                      )}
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
                    Chưa có video nào. Bấm "Bắt đầu quay màn hình" ở trên, hoặc bấm "Ghi cuộc họp" trong phòng họp.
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

import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { LogIn } from "lucide-react";
import { api } from "../lib/api.js";
import AccessWaiter from "./AccessWaiter.jsx";

export default function JoinByCode() {
  const navigate = useNavigate();
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [waiting, setWaiting] = useState(null);

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      const result = await api(`/meetings/${code.trim()}/request-access`, { method: "POST" });
      if (result.status === "allowed") {
        navigate(`/room/${result.meeting_code}`);
      } else {
        setWaiting({ requestId: result.request_id, code: result.meeting_code });
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="card">
      <h2>
        <LogIn size={18} /> Tham gia bằng mã phòng
      </h2>
      {waiting ? (
        <div className="stack">
          <AccessWaiter
            requestId={waiting.requestId}
            onApproved={() => navigate(`/room/${waiting.code}`)}
            onDenied={() => {
              setWaiting(null);
              setError("Yêu cầu vào phòng đã bị từ chối.");
            }}
          />
          <div>
            <button type="button" className="ghost" onClick={() => setWaiting(null)}>
              Hủy chờ
            </button>
          </div>
        </div>
      ) : (
        <form className="stack" onSubmit={submit}>
          <label>
            Mã phòng
            <input
              inputMode="numeric"
              placeholder="Ví dụ: 482917305"
              value={code}
              onChange={(e) => setCode(e.target.value)}
              required
              maxLength={16}
            />
          </label>
          {error && <div className="error">{error}</div>}
          <div>
            <button type="submit" disabled={busy || !code.trim()}>
              {busy ? "Đang xử lý..." : "Tham gia"}
            </button>
          </div>
          <p className="muted">
            Nếu bạn không nằm trong danh sách mời, yêu cầu sẽ được gửi tới trưởng phòng để phê duyệt.
          </p>
        </form>
      )}
    </section>
  );
}

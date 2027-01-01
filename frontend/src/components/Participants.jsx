import { useState } from "react";
import { useParticipants } from "@livekit/components-react";
import { api } from "../lib/api.js";

export default function Participants({ meetingCode, isHost, hidden, onToggleHidden, onShowAll }) {
  const participants = useParticipants();
  const [error, setError] = useState("");
  const hiddenCount = participants.filter((p) => !p.isLocal && hidden.has(p.identity)).length;

  async function remove(identity, name) {
    if (!window.confirm(`Đưa ${name} ra khỏi cuộc họp?`)) return;
    setError("");
    try {
      await api(`/meetings/${meetingCode}/participants/${encodeURIComponent(identity)}/remove`, {
        method: "POST",
      });
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="participants">
      <div className="panel-head">
        <div className="panel-title">Người tham gia ({participants.length})</div>
        {hiddenCount > 0 && (
          <button className="small ghost" onClick={onShowAll}>
            Hiện tất cả
          </button>
        )}
      </div>
      <p className="muted">Bỏ chọn để ẩn video của người đó trên màn hình của bạn. Video của bạn luôn hiển thị.</p>
      {error && <div className="chat-error">{error}</div>}
      <ul className="participant-list">
        {participants.map((p) => {
          const label = p.name || p.identity;
          return (
            <li key={p.identity} className="participant-item">
              <label className="pick-row">
                {p.isLocal ? (
                  <span className="pick-self" title="Luôn hiển thị">
                    ●
                  </span>
                ) : (
                  <input
                    type="checkbox"
                    checked={!hidden.has(p.identity)}
                    onChange={() => onToggleHidden(p.identity)}
                    aria-label={`Hiển thị video của ${label}`}
                  />
                )}
                <span className="pick-name">
                  {label}
                  {p.isLocal ? " (bạn)" : ""}
                </span>
              </label>
              {isHost && !p.isLocal && (
                <button className="small danger" onClick={() => remove(p.identity, label)}>
                  Đưa ra
                </button>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
import { useState } from "react";
import { useParticipants } from "@livekit/components-react";
import { api } from "../lib/api.js";

export default function Participants({ meetingCode, isHost }) {
  const participants = useParticipants();
  const [error, setError] = useState("");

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
      <div className="panel-title">Người tham gia ({participants.length})</div>
      {error && <div className="chat-error">{error}</div>}
      <ul className="participant-list">
        {participants.map((p) => {
          const label = p.name || p.identity;
          return (
            <li key={p.identity} className="participant-item">
              <span>
                {label}
                {p.isLocal ? " (bạn)" : ""}
              </span>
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

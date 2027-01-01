import { Fragment, useState } from "react";
import { Track } from "livekit-client";
import { useParticipants } from "@livekit/components-react";
import { Maximize2, Minimize2, MonitorUp } from "lucide-react";
import { api } from "../lib/api.js";
import { trackKey } from "../lib/tracks.js";

export default function Participants({
  meetingCode,
  isHost,
  tracks,
  hidden,
  focusKey,
  onToggleHidden,
  onToggleFocus,
  onShowAll,
}) {
  const participants = useParticipants();
  const [error, setError] = useState("");
  const hiddenCount = tracks.filter((t) => hidden.has(trackKey(t.participant.identity, t.source))).length;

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

  function hasTrack(identity, source) {
    return tracks.some((t) => t.participant.identity === identity && t.source === source);
  }

  function visibilityCheckbox(key, label) {
    return (
      <input
        type="checkbox"
        checked={!hidden.has(key)}
        onChange={() => onToggleHidden(key)}
        aria-label={`Hiển thị ${label}`}
      />
    );
  }

  function focusButton(key) {
    const active = focusKey === key;
    return (
      <button
        type="button"
        className={active ? "small" : "small ghost"}
        onClick={() => onToggleFocus(key)}
        aria-pressed={active}
        title={active ? "Thu nhỏ về xem lưới" : "Phóng to màn hình này"}
      >
        {active ? <Minimize2 size={14} /> : <Maximize2 size={14} />}
        <span>{active ? "Thu nhỏ" : "Phóng to"}</span>
      </button>
    );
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
      <p className="muted">
        Bỏ chọn để ẩn camera hoặc màn hình chia sẻ của ai đó trên màn hình của bạn. Camera của bạn luôn hiển thị.
      </p>
      {error && <div className="chat-error">{error}</div>}
      <ul className="participant-list">
        {participants.map((p) => {
          const name = p.name || p.identity;
          const cameraKey = trackKey(p.identity, Track.Source.Camera);
          const screenKey = trackKey(p.identity, Track.Source.ScreenShare);
          const sharing = hasTrack(p.identity, Track.Source.ScreenShare);
          return (
            <Fragment key={p.identity}>
              <li className="participant-item">
                <label className="pick-row">
                  {p.isLocal ? (
                    <span className="pick-self" title="Luôn hiển thị">
                      ●
                    </span>
                  ) : (
                    visibilityCheckbox(cameraKey, `camera của ${name}`)
                  )}
                  <span className="pick-name">
                    {name}
                    {p.isLocal ? " (bạn)" : ""}
                  </span>
                </label>
                <div className="row-actions">
                  {focusButton(cameraKey)}
                  {isHost && !p.isLocal && (
                    <button className="small danger" onClick={() => remove(p.identity, name)}>
                      Đưa ra
                    </button>
                  )}
                </div>
              </li>
              {sharing && (
                <li className="participant-item participant-sub">
                  <label className="pick-row">
                    {visibilityCheckbox(screenKey, `màn hình của ${name}`)}
                    <MonitorUp size={14} className="sub-icon" />
                    <span className="pick-name">Màn hình {p.isLocal ? "của bạn" : `của ${name}`}</span>
                  </label>
                  <div className="row-actions">{focusButton(screenKey)}</div>
                </li>
              )}
            </Fragment>
          );
        })}
      </ul>
    </div>
  );
}
import { Fragment, useEffect, useReducer, useState } from "react";
import { RoomEvent, Track } from "livekit-client";
import { useParticipants, useRoomContext } from "@livekit/components-react";
import { Hand, Maximize2, Minimize2, MonitorUp } from "lucide-react";
import { api } from "../lib/api.js";
import { trackKey } from "../lib/tracks.js";
import { sourceBlocked } from "../lib/roomSignals.js";

const LOCKS = [
  ["lock_mic", "Khóa micro của mọi người"],
  ["lock_camera", "Khóa camera của mọi người"],
  ["lock_screen", "Khóa chia sẻ màn hình"],
  ["lock_chat", "Khóa chat"],
];

export default function Participants({
  meetingCode,
  isHost,
  tracks,
  hidden,
  focusKey,
  onToggleHidden,
  onToggleFocus,
  onShowAll,
  controls,
  onLock,
  raised,
  onLower,
}) {
  const room = useRoomContext();
  const participants = useParticipants();
  const [error, setError] = useState("");
  const [, bump] = useReducer((n) => n + 1, 0);
  const hiddenCount = tracks.filter((t) => hidden.has(trackKey(t.participant.identity, t.source))).length;

  useEffect(() => {
    room.on(RoomEvent.ParticipantPermissionsChanged, bump);
    return () => room.off(RoomEvent.ParticipantPermissionsChanged, bump);
  }, [room]);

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

  async function control(identity, action) {
    setError("");
    try {
      await api(`/meetings/${meetingCode}/participants/${encodeURIComponent(identity)}/control`, {
        method: "POST",
        body: { action },
      });
    } catch (err) {
      setError(err.message);
    }
  }

  async function lock(key, value) {
    setError("");
    try {
      const next = await api(`/meetings/${meetingCode}/controls`, { method: "POST", body: { [key]: value } });
      onLock(next);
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

  function hostButtons(p) {
    if (!isHost || p.isLocal) return null;
    const micBlocked = sourceBlocked(p, Track.Source.Microphone);
    const camBlocked = sourceBlocked(p, Track.Source.Camera);
    return (
      <>
        <button className="small ghost" disabled={!p.isMicrophoneEnabled} onClick={() => control(p.identity, "mute_mic")}>
          Tắt mic
        </button>
        <button className="small ghost" disabled={!p.isCameraEnabled} onClick={() => control(p.identity, "mute_camera")}>
          Tắt cam
        </button>
        <button
          className={micBlocked ? "small" : "small ghost"}
          onClick={() => control(p.identity, micBlocked ? "allow_mic" : "block_mic")}
        >
          {micBlocked ? "Mở mic" : "Khóa mic"}
        </button>
        <button
          className={camBlocked ? "small" : "small ghost"}
          onClick={() => control(p.identity, camBlocked ? "allow_camera" : "block_camera")}
        >
          {camBlocked ? "Mở cam" : "Khóa cam"}
        </button>
        <button className="small danger" onClick={() => remove(p.identity, p.name || p.identity)}>
          Đưa ra
        </button>
      </>
    );
  }

  function screenHostButtons(p) {
    if (!isHost || p.isLocal) return null;
    const screenBlocked = sourceBlocked(p, Track.Source.ScreenShare);
    return (
      <>
        <button className="small ghost" onClick={() => control(p.identity, "mute_screen")}>
          Tắt chia sẻ
        </button>
        <button
          className={screenBlocked ? "small" : "small ghost"}
          onClick={() => control(p.identity, screenBlocked ? "allow_screen" : "block_screen")}
        >
          {screenBlocked ? "Mở chia sẻ" : "Khóa chia sẻ"}
        </button>
      </>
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
      {isHost && controls && (
        <div className="host-controls">
          <div className="host-controls-title">Điều khiển cả phòng</div>
          {LOCKS.map(([key, label]) => (
            <label key={key} className="lock-row">
              <input type="checkbox" checked={Boolean(controls[key])} onChange={(e) => lock(key, e.target.checked)} />
              <span>{label}</span>
            </label>
          ))}
        </div>
      )}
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
          const handUp = raised?.has(p.identity);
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
                  {handUp && (
                    <span className="hand-badge" title="Đang giơ tay">
                      <Hand size={14} />
                    </span>
                  )}
                </label>
                <div className="row-actions">
                  {focusButton(cameraKey)}
                  {isHost && handUp && (
                    <button className="small ghost" onClick={() => onLower(p.identity)}>
                      Hạ tay
                    </button>
                  )}
                  {hostButtons(p)}
                </div>
              </li>
              {sharing && (
                <li className="participant-item participant-sub">
                  <label className="pick-row">
                    {visibilityCheckbox(screenKey, `màn hình của ${name}`)}
                    <MonitorUp size={14} className="sub-icon" />
                    <span className="pick-name">Màn hình {p.isLocal ? "của bạn" : `của ${name}`}</span>
                  </label>
                  <div className="row-actions">
                    {focusButton(screenKey)}
                    {screenHostButtons(p)}
                  </div>
                </li>
              )}
            </Fragment>
          );
        })}
      </ul>
    </div>
  );
}

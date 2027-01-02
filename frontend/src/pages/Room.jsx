import { useEffect, useReducer, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { DisconnectReason, RoomEvent, Track } from "livekit-client";
import {
  GridLayout,
  LiveKitRoom,
  ParticipantTile,
  useMaybeTrackRefContext,
  RoomAudioRenderer,
  StartAudio,
  useLocalParticipant,
  useRoomContext,
  useTracks,
} from "@livekit/components-react";
import {
  Circle,
  Hand,
  LogOut,
  Maximize2,
  Minimize2,
  Mic,
  MicOff,
  MessageSquare,
  MonitorOff,
  MonitorUp,
  PhoneOff,
  Smile,
  StickyNote,
  Users,
  Video,
  VideoOff,
} from "lucide-react";
import { api, apiUploadBlob } from "../lib/api.js";
import { RoomRecorder, recordingSupported } from "../lib/recorder.js";
import { isSelfCamera, keyOf, trackLabel } from "../lib/tracks.js";
import { canPublishSource, isHostIdentity, publishSignal, readSignal, SIGNAL_TOPICS } from "../lib/roomSignals.js";
import Chat from "../components/Chat.jsx";
import Participants from "../components/Participants.jsx";
import NotesPanel from "../components/NotesPanel.jsx";
import AccessWaiter from "../components/AccessWaiter.jsx";
import Elapsed from "../components/Elapsed.jsx";
import { formatClockTime } from "../lib/format.js";

const ROOM_OPTIONS = { adaptiveStream: true, dynacast: true };
const REACTIONS = ["👍", "👏", "❤️", "😂", "🎉"];
const REACTION_LIFETIME_MS = 3000;

function resolveServerUrl(url) {
  const parsed = new URL(url);
  if (["localhost", "127.0.0.1"].includes(parsed.hostname)) {
    parsed.hostname = window.location.hostname;
  }
  return parsed.toString();
}

function describeDisconnect(reason) {
  switch (reason) {
    case DisconnectReason.CLIENT_INITIATED:
      return "Bạn đã rời khỏi cuộc họp.";
    case DisconnectReason.ROOM_DELETED:
      return "Cuộc họp đã kết thúc.";
    case DisconnectReason.PARTICIPANT_REMOVED:
      return "Bạn đã bị đưa ra khỏi cuộc họp.";
    case DisconnectReason.DUPLICATE_IDENTITY:
      return "Bạn đã tham gia cuộc họp từ một nơi khác.";
    default:
      return `Mất kết nối tới máy chủ họp (${DisconnectReason[reason] ?? reason}). Kiểm tra LiveKit đang chạy và giá trị LIVEKIT_URL.`;
  }
}

async function notifyLeft(code) {
  try {
    await api(`/meetings/${code}/leave`, { method: "POST" });
  } catch {}
}

export default function Room() {
  const { code } = useParams();
  const navigate = useNavigate();
  const [join, setJoin] = useState(null);
  const [gate, setGate] = useState(null);
  const [gateBusy, setGateBusy] = useState(false);
  const [error, setError] = useState("");
  const [ended, setEnded] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [options, setOptions] = useState(null);
  const [conflict, setConflict] = useState("");
  const [takeoverBusy, setTakeoverBusy] = useState(false);

  useEffect(() => {
    api("/auth/options")
      .then(setOptions)
      .catch(() => setOptions({ recording_enabled: false }));
  }, []);

  useEffect(() => {
    let cancelled = false;
    setJoin(null);
    setError("");
    setEnded("");
    setGate(null);
    setConflict("");
    api(`/meetings/${code}/join`, { method: "POST" })
      .then((data) => {
        if (!cancelled) setJoin(data);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err.status === 403) setGate({ requestId: null, message: err.message });
        else if (err.status === 409) setConflict(err.message);
        else setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [code, attempt]);

  async function requestAccess() {
    setGateBusy(true);
    setGate((g) => ({ ...g, message: "" }));
    try {
      const result = await api(`/meetings/${code}/request-access`, { method: "POST" });
      if (result.status === "allowed") {
        setAttempt((n) => n + 1);
      } else {
        setGate({ requestId: result.request_id, message: "" });
      }
    } catch (err) {
      setGate({ requestId: null, message: err.message });
    } finally {
      setGateBusy(false);
    }
  }

  async function takeOver() {
    setTakeoverBusy(true);
    try {
      const data = await api(`/meetings/${code}/join?force=true`, { method: "POST" });
      setConflict("");
      setJoin(data);
    } catch (err) {
      setConflict("");
      setError(err.message);
    } finally {
      setTakeoverBusy(false);
    }
  }

  if (error) {
    return (
      <div className="center">
        <div className="error">{error}</div>
        <button onClick={() => navigate("/")}>Về trang chủ</button>
      </div>
    );
  }

  if (ended) {
    return (
      <div className="center">
        <div>{ended}</div>
        <button onClick={() => navigate("/")}>Về trang chủ</button>
      </div>
    );
  }

  if (conflict) {
    return (
      <div className="center gate">
        <section className="card gate-card">
          <h2>Tài khoản đang ở nơi khác</h2>
          <p className="muted">{conflict}</p>
          <p className="muted">Nếu tiếp tục, kết nối trên thiết bị kia sẽ bị đưa ra khỏi cuộc họp.</p>
          <div className="row">
            <button onClick={takeOver} disabled={takeoverBusy}>
              {takeoverBusy ? "Đang vào..." : "Đưa thiết bị kia ra và vào"}
            </button>
            <button className="ghost" onClick={() => navigate("/")}>
              Hủy
            </button>
          </div>
        </section>
      </div>
    );
  }

  if (gate) {
    return (
      <div className="center gate">
        <section className="card gate-card">
          <h2>Cần phê duyệt để vào phòng</h2>
          {gate.requestId ? (
            <AccessWaiter
              requestId={gate.requestId}
              onApproved={() => setAttempt((n) => n + 1)}
              onDenied={() => setGate({ requestId: null, message: "Yêu cầu vào phòng đã bị từ chối." })}
            />
          ) : (
            <>
              <p className="muted">Bạn không nằm trong danh sách mời. Gửi yêu cầu tới trưởng phòng để được vào.</p>
              {gate.message && <div className="error">{gate.message}</div>}
              <div className="row">
                <button onClick={requestAccess} disabled={gateBusy}>
                  Gửi yêu cầu vào phòng
                </button>
                <button className="ghost" onClick={() => navigate("/")}>
                  Về trang chủ
                </button>
              </div>
            </>
          )}
        </section>
      </div>
    );
  }

  if (!join) return <div className="center">Đang vào phòng họp...</div>;

  return (
    <div className="room">
      <LiveKitRoom
        serverUrl={resolveServerUrl(join.server_url)}
        token={join.token}
        connect
        video
        audio
        options={ROOM_OPTIONS}
        onDisconnected={(reason) => {
          if (reason !== DisconnectReason.PARTICIPANT_REMOVED && reason !== DisconnectReason.DUPLICATE_IDENTITY) {
            notifyLeft(join.meeting.code);
          }
          setEnded(describeDisconnect(reason));
        }}
        className="room-inner"
      >
        <RoomLayout
          meeting={join.meeting}
          isHost={join.is_host}
          recordingEnabled={Boolean(options?.recording_enabled)}
          initialControls={join.controls}
        />
      </LiveKitRoom>
    </div>
  );
}

function CtrlButton({ icon: Icon, label, onClick, disabled, variant = "", pressed }) {
  return (
    <button
      type="button"
      className={`media-btn ${variant}`.trim()}
      onClick={onClick}
      disabled={disabled}
      aria-label={label}
      title={label}
      aria-pressed={pressed}
    >
      <Icon size={18} />
      <span className="btn-label">{label}</span>
    </button>
  );
}

function RaiseTile({ raised, ...props }) {
  const contextRef = useMaybeTrackRefContext();
  const identity = (props.trackRef ?? contextRef)?.participant?.identity;
  const up = Boolean(identity) && Boolean(raised?.has(identity));
  return <ParticipantTile {...props} className={up ? "tile-raised" : undefined} />;
}

function RoomLayout({ meeting, isHost, recordingEnabled, initialControls }) {
  const room = useRoomContext();
  const { localParticipant, isMicrophoneEnabled, isCameraEnabled, isScreenShareEnabled } = useLocalParticipant();
  const tracks = useTracks(
    [
      { source: Track.Source.Camera, withPlaceholder: true },
      { source: Track.Source.ScreenShare, withPlaceholder: false },
    ],
    { onlySubscribed: false }
  );
  const [panels, setPanels] = useState(() => {
    const wide = window.innerWidth > 640;
    return { chat: wide, people: wide, notes: false };
  });
  const [hidden, setHidden] = useState(() => new Set());
  const [focusKey, setFocusKey] = useState("");
  const [fullscreen, setFullscreen] = useState(false);
  const layoutRef = useRef(null);
  const [recording, setRecording] = useState(false);
  const [recordingSince, setRecordingSince] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const recorderRef = useRef(null);
  const sessionRef = useRef(null);
  const canRecord = recordingEnabled && recordingSupported();

  const [controls, setControls] = useState(initialControls);
  const [handUp, setHandUp] = useState(false);
  const handRef = useRef(false);
  const [raised, setRaised] = useState(() => new Set());
  const [reactions, setReactions] = useState([]);
  const [reactionsOpen, setReactionsOpen] = useState(false);
  const [, refresh] = useReducer((n) => n + 1, 0);
  const hostId = meeting.host.id;

  const selfCamera = tracks.find(isSelfCamera);
  const visibleTracks = tracks.filter((t) => !hidden.has(keyOf(t)));
  const focused = visibleTracks.find((t) => keyOf(t) === focusKey);
  const gridTracks = visibleTracks.filter((t) => !isSelfCamera(t));
  const cameraIsMain = Boolean(selfCamera) && (focused ? isSelfCamera(focused) : gridTracks.length === 0);
  const mainTracks = focused ? [focused] : gridTracks;
  const focusOptions = visibleTracks.map((t) => ({ key: keyOf(t), label: trackLabel(t) }));
  const fullscreenSupported = document.fullscreenEnabled === true;
  const micAllowed = canPublishSource(localParticipant, Track.Source.Microphone);
  const camAllowed = canPublishSource(localParticipant, Track.Source.Camera);
  const screenAllowed = canPublishSource(localParticipant, Track.Source.ScreenShare);
  const screenSupported = typeof navigator !== "undefined" && Boolean(navigator.mediaDevices?.getDisplayMedia);
  const chatLocked = Boolean(controls?.lock_chat) && !isHost;

  function toggleHidden(key) {
    setHidden((current) => {
      const next = new Set(current);
      if (next.has(key)) next.delete(key);
      else next.add(key);
      return next;
    });
  }

  function toggleFocus(key) {
    setFocusKey((current) => (current === key ? "" : key));
  }

  function setRaisedFor(identity, up) {
    setRaised((current) => {
      const next = new Set(current);
      if (up) next.add(identity);
      else next.delete(identity);
      return next;
    });
  }

  function pushReaction(emoji, name) {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2)}`;
    setReactions((items) => [...items, { id, emoji, name }].slice(-20));
    setTimeout(() => setReactions((items) => items.filter((r) => r.id !== id)), REACTION_LIFETIME_MS);
  }

  function setHand(up) {
    handRef.current = up;
    setHandUp(up);
    setRaisedFor(room.localParticipant.identity, up);
    publishSignal(room, SIGNAL_TOPICS.hand, { type: "raise", raised: up }).catch(() => {});
  }

  useEffect(() => {
    function onData(payload, participant, _kind, topic) {
      if (!participant) return;
      const msg = readSignal(payload);
      if (!msg) return;
      const fromHost = isHostIdentity(participant.identity, hostId);
      if (topic === SIGNAL_TOPICS.controls && fromHost && msg.controls) {
        setControls(msg.controls);
      } else if (topic === SIGNAL_TOPICS.hand) {
        if (msg.type === "raise") setRaisedFor(participant.identity, Boolean(msg.raised));
        else if (msg.type === "sync" && handRef.current) {
          publishSignal(room, SIGNAL_TOPICS.hand, { type: "raise", raised: true }).catch(() => {});
        } else if (msg.type === "lower" && fromHost && msg.target === room.localParticipant.identity && handRef.current) {
          setHand(false);
        }
      } else if (topic === SIGNAL_TOPICS.reaction && typeof msg.emoji === "string") {
        pushReaction(msg.emoji, participant.name || participant.identity);
      }
    }
    function onLeft(participant) {
      setRaisedFor(participant.identity, false);
    }
    room.on(RoomEvent.DataReceived, onData);
    room.on(RoomEvent.ParticipantPermissionsChanged, refresh);
    room.on(RoomEvent.ParticipantDisconnected, onLeft);
    function requestSync() {
      publishSignal(room, SIGNAL_TOPICS.hand, { type: "sync" }).catch(() => {});
    }
    if (room.state === "connected") requestSync();
    else room.once(RoomEvent.Connected, requestSync);
    return () => {
      room.off(RoomEvent.DataReceived, onData);
      room.off(RoomEvent.ParticipantPermissionsChanged, refresh);
      room.off(RoomEvent.ParticipantDisconnected, onLeft);
      room.off(RoomEvent.Connected, requestSync);
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [room, hostId]);

  useEffect(() => {
    function syncFullscreen() {
      setFullscreen(document.fullscreenElement !== null && document.fullscreenElement === layoutRef.current);
    }
    document.addEventListener("fullscreenchange", syncFullscreen);
    return () => document.removeEventListener("fullscreenchange", syncFullscreen);
  }, []);

  async function toggleFullscreen() {
    setNotice("");
    try {
      if (document.fullscreenElement) await document.exitFullscreen();
      else await layoutRef.current?.requestFullscreen();
    } catch (err) {
      setNotice(`Không bật được toàn màn hình: ${err.message}`);
    }
  }

  async function toggleMedia(kind) {
    setNotice("");
    try {
      if (kind === "mic") {
        if (!isMicrophoneEnabled && !micAllowed) return setNotice("Người tổ chức đã khóa micro.");
        await localParticipant.setMicrophoneEnabled(!isMicrophoneEnabled);
      }
      if (kind === "cam") {
        if (!isCameraEnabled && !camAllowed) return setNotice("Người tổ chức đã khóa camera.");
        await localParticipant.setCameraEnabled(!isCameraEnabled);
      }
      if (kind === "screen") {
        if (!screenSupported && !isScreenShareEnabled) {
          return setNotice("Trình duyệt chỉ cho chia sẻ màn hình khi mở trang bằng https:// hoặc http://localhost.");
        }
        if (!isScreenShareEnabled && !screenAllowed) return setNotice("Người tổ chức đã khóa chia sẻ màn hình.");
        await localParticipant.setScreenShareEnabled(!isScreenShareEnabled);
      }
    } catch (err) {
      setNotice(`Không bật được thiết bị: ${err.message}`);
    }
  }

  function togglePanel(name) {
    setPanels((current) => ({ ...current, [name]: !current[name] }));
  }

  function lowerHand(identity) {
    publishSignal(room, SIGNAL_TOPICS.hand, { type: "lower", target: identity }).catch(() => {});
    setRaisedFor(identity, false);
  }

  function sendReaction(emoji) {
    pushReaction(emoji, localParticipant.name || localParticipant.identity);
    publishSignal(room, SIGNAL_TOPICS.reaction, { emoji }).catch(() => {});
    setReactionsOpen(false);
  }

  function applyControls(next) {
    setControls(next);
    publishSignal(room, SIGNAL_TOPICS.controls, { controls: next }).catch(() => {});
  }

  async function startRecording() {
    setBusy(true);
    setNotice("");
    let rec = null;
    try {
      rec = await api(`/meetings/${meeting.code}/recordings`, { method: "POST" });
      const recorder = new RoomRecorder(room, {
        onChunk: (blob) => apiUploadBlob(`/recordings/${rec.id}/chunks`, blob),
        onError: (err) => setNotice(`Lỗi ghi hình: ${err.message}`),
      });
      recorder.start();
      recorderRef.current = recorder;
      sessionRef.current = { id: rec.id, startedAt: Date.now() };
      setRecording(true);
      setRecordingSince(sessionRef.current.startedAt);
      setNotice("Đang ghi hình cuộc họp. Video chỉ mình bạn xem và tải về được.");
    } catch (err) {
      if (rec) await closeRecording(rec.id, 0);
      setNotice(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function closeRecording(id, duration) {
    try {
      await api(`/recordings/${id}/stop`, { method: "POST", body: { duration_seconds: duration } });
    } catch {}
  }

  async function stopRecording() {
    const recorder = recorderRef.current;
    const session = sessionRef.current;
    recorderRef.current = null;
    sessionRef.current = null;
    setRecording(false);
    setRecordingSince(null);
    if (!recorder || !session) return;
    await recorder.stop();
    const duration = Math.round((Date.now() - session.startedAt) / 1000);
    await closeRecording(session.id, duration);
  }

  async function toggleRecording() {
    if (recording) {
      setBusy(true);
      await stopRecording();
      setBusy(false);
      setNotice("Đã dừng ghi hình. Bản ghi được lưu trong mục Video đã lưu.");
    } else {
      await startRecording();
    }
  }

  useEffect(() => {
    return () => {
      stopRecording();
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  async function leaveRoom() {
    setBusy(true);
    await stopRecording();
    await notifyLeft(meeting.code);
    room.disconnect();
  }

  async function endMeeting() {
    if (!window.confirm("Kết thúc cuộc họp cho tất cả mọi người?")) return;
    setBusy(true);
    await stopRecording();
    try {
      await api(`/meetings/${meeting.code}/end`, { method: "POST" });
    } catch (err) {
      setNotice(err.message);
      setBusy(false);
    }
  }

  const showSide = panels.chat || panels.people || panels.notes;
  const insecure = !window.isSecureContext;

  return (
    <div className="room-layout" ref={layoutRef}>
      {insecure && (
        <div className="warning-banner">
          <strong>Không thể dùng camera và micro.</strong> Trang đang mở bằng địa chỉ http không an toàn ({window.location.origin}).
          Trên máy này, mở <code>chrome://flags/#unsafely-treat-insecure-origin-as-secure</code> (Edge: <code>edge://flags/#unsafely-treat-insecure-origin-as-secure</code>),
          điền <code>{window.location.origin}</code>, chọn Enabled, rồi đóng hẳn và mở lại trình duyệt.
          Hoặc mở trang bằng localhost trên máy chạy server.
        </div>
      )}
      <div className="room-toolbar">
        <strong>{meeting.title}</strong>
        <span className="muted">Mã: {meeting.code}</span>
        {meeting.started_at && (
          <span className="muted room-started">
            <span className="room-started-label">Bắt đầu </span>
            {formatClockTime(meeting.started_at)}
          </span>
        )}
        {recording && (
          <span className="rec-badge">
            <Circle size={10} fill="currentColor" /> REC <Elapsed since={recordingSince} />
          </span>
        )}
        {raised.size > 0 && (
          <div className="raised-wrap">
            <button type="button" className="raised-count" aria-label={`${raised.size} người đang giơ tay`}>
              <Hand size={14} /> {raised.size}
            </button>
            <div className="raised-pop" role="tooltip">
              <div className="raised-pop-title">Đang giơ tay</div>
              {[...raised].map((id) => (
                <div key={id} className="raised-pop-name">
                  {room.getParticipantByIdentity(id)?.name || id}
                  {id === room.localParticipant.identity ? " (bạn)" : ""}
                </div>
              ))}
            </div>
          </div>
        )}
        {notice && <span className="notice-inline">{notice}</span>}
        <span className="spacer" />
        <div className="toolbar-actions">
          <select
            className="focus-select"
            value={focused ? focusKey : ""}
            onChange={(e) => setFocusKey(e.target.value)}
            aria-label="Màn hình hiển thị lớn"
          >
            <option value="">Xem lưới</option>
            {focusOptions.map((o) => (
              <option key={o.key} value={o.key}>
                {o.label}
              </option>
            ))}
          </select>
          {fullscreenSupported && (
            <button
              type="button"
              className="ghost small"
              onClick={toggleFullscreen}
              aria-pressed={fullscreen}
              title={fullscreen ? "Thoát toàn màn hình" : "Toàn màn hình"}
            >
              {fullscreen ? <Minimize2 size={16} /> : <Maximize2 size={16} />}
              <span className="btn-text">{fullscreen ? "Thoát toàn màn hình" : "Toàn màn hình"}</span>
            </button>
          )}
        </div>
      </div>
      <div className="room-body">
        <div className="video-area">
          <div className="stage">
            <div className="stage-main">
              {cameraIsMain ? (
                <RaiseTile raised={raised} trackRef={selfCamera} />
              ) : (
                <GridLayout tracks={mainTracks}>
                  <RaiseTile raised={raised} />
                </GridLayout>
              )}
            </div>
            {selfCamera && !cameraIsMain && (
              <div className="self-view">
                <RaiseTile raised={raised} trackRef={selfCamera} />
              </div>
            )}
            <div className="stage-audio">
              <StartAudio label="Bấm để bật âm thanh" />
            </div>
            <div className="reaction-layer" aria-hidden="true">
              {reactions.map((r, index) => (
                <span key={r.id} className="reaction-float" style={{ left: `${15 + ((index * 17) % 70)}%` }}>
                  <span className="reaction-emoji">{r.emoji}</span>
                  <span className="reaction-name">{r.name}</span>
                </span>
              ))}
            </div>
          </div>
        </div>
        {showSide && (
          <aside className="side">
            {panels.people && (
              <Participants
                meetingCode={meeting.code}
                isHost={isHost}
                tracks={tracks}
                hidden={hidden}
                focusKey={focused ? focusKey : ""}
                onToggleHidden={toggleHidden}
                onToggleFocus={toggleFocus}
                onShowAll={() => setHidden(new Set())}
                controls={controls}
                onLock={applyControls}
                raised={raised}
                onLower={lowerHand}
              />
            )}
            {panels.notes && <NotesPanel meetingCode={meeting.code} />}
            {panels.chat && <Chat meetingCode={meeting.code} locked={chatLocked} />}
          </aside>
        )}
      </div>
      {reactionsOpen && (
        <div className="reaction-bar" role="group" aria-label="Phản ứng nhanh">
          {REACTIONS.map((emoji) => (
            <button key={emoji} type="button" className="reaction-pick" onClick={() => sendReaction(emoji)} aria-label={`Gửi ${emoji}`}>
              {emoji}
            </button>
          ))}
        </div>
      )}
      <div className="call-controls">
        <CtrlButton
          icon={isMicrophoneEnabled ? Mic : MicOff}
          label={isMicrophoneEnabled ? "Tắt micro" : "Bật micro"}
          variant={isMicrophoneEnabled ? "" : "off"}
          pressed={isMicrophoneEnabled}
          disabled={!micAllowed && !isMicrophoneEnabled}
          onClick={() => toggleMedia("mic")}
        />
        <CtrlButton
          icon={isCameraEnabled ? Video : VideoOff}
          label={isCameraEnabled ? "Tắt camera" : "Bật camera"}
          variant={isCameraEnabled ? "" : "off"}
          pressed={isCameraEnabled}
          disabled={!camAllowed && !isCameraEnabled}
          onClick={() => toggleMedia("cam")}
        />
        <CtrlButton
          icon={isScreenShareEnabled ? MonitorOff : MonitorUp}
          label={isScreenShareEnabled ? "Dừng chia sẻ" : "Chia sẻ màn hình"}
          variant={isScreenShareEnabled ? "on" : ""}
          pressed={isScreenShareEnabled}
          disabled={(!screenAllowed || !screenSupported) && !isScreenShareEnabled}
          onClick={() => toggleMedia("screen")}
        />
        <CtrlButton
          icon={Hand}
          label={handUp ? "Hạ tay" : "Giơ tay"}
          variant={handUp ? "on" : ""}
          pressed={handUp}
          onClick={() => setHand(!handRef.current)}
        />
        <CtrlButton
          icon={Smile}
          label="Phản ứng"
          variant={reactionsOpen ? "on" : ""}
          pressed={reactionsOpen}
          onClick={() => setReactionsOpen((open) => !open)}
        />
        <CtrlButton
          icon={Users}
          label="Người tham gia"
          variant={panels.people ? "on" : ""}
          pressed={panels.people}
          onClick={() => togglePanel("people")}
        />
        <CtrlButton
          icon={StickyNote}
          label="Ghi chú"
          variant={panels.notes ? "on" : ""}
          pressed={panels.notes}
          onClick={() => togglePanel("notes")}
        />
        <CtrlButton
          icon={MessageSquare}
          label="Chat"
          variant={panels.chat ? "on" : ""}
          pressed={panels.chat}
          onClick={() => togglePanel("chat")}
        />
        {canRecord && (
          <CtrlButton
            icon={Circle}
            label={recording ? "Dừng ghi" : "Ghi cuộc họp"}
            variant={recording ? "rec" : ""}
            pressed={recording}
            disabled={busy}
            onClick={toggleRecording}
          />
        )}
        {isHost && (
          <CtrlButton icon={PhoneOff} label="Kết thúc" variant="end" disabled={busy} onClick={endMeeting} />
        )}
        <CtrlButton icon={LogOut} label="Rời phòng" disabled={busy} onClick={leaveRoom} />
      </div>
      <RoomAudioRenderer />
    </div>
  );
}

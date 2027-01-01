import { useEffect, useRef, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { DisconnectReason, Track } from "livekit-client";
import {
  GridLayout,
  LiveKitRoom,
  ParticipantTile,
  RoomAudioRenderer,
  StartAudio,
  useLocalParticipant,
  useRoomContext,
  useTracks,
} from "@livekit/components-react";
import { Circle, LogOut, Mic, MicOff, MonitorOff, MonitorUp, Video, VideoOff } from "lucide-react";
import { api, apiUploadBlob } from "../lib/api.js";
import { RoomRecorder, recordingSupported } from "../lib/recorder.js";
import Chat from "../components/Chat.jsx";
import Participants from "../components/Participants.jsx";
import AccessWaiter from "../components/AccessWaiter.jsx";

const ROOM_OPTIONS = { adaptiveStream: true, dynacast: true };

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
    api(`/meetings/${code}/join`, { method: "POST" })
      .then((data) => {
        if (!cancelled) setJoin(data);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err.status === 403) setGate({ requestId: null, message: err.message });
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
          notifyLeft(join.meeting.code);
          setEnded(describeDisconnect(reason));
        }}
        className="room-inner"
      >
        <RoomLayout
          meeting={join.meeting}
          isHost={join.is_host}
          recordingEnabled={Boolean(options?.recording_enabled)}
        />
      </LiveKitRoom>
    </div>
  );
}

function RoomLayout({ meeting, isHost, recordingEnabled }) {
  const room = useRoomContext();
  const { localParticipant, isMicrophoneEnabled, isCameraEnabled, isScreenShareEnabled } = useLocalParticipant();
  const tracks = useTracks(
    [
      { source: Track.Source.Camera, withPlaceholder: true },
      { source: Track.Source.ScreenShare, withPlaceholder: false },
    ],
    { onlySubscribed: false }
  );
  const [panels, setPanels] = useState({ chat: true, people: true });
  const [recording, setRecording] = useState(false);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  const recorderRef = useRef(null);
  const sessionRef = useRef(null);
  const canRecord = isHost && recordingEnabled && recordingSupported();

  async function toggleMedia(kind) {
    setNotice("");
    try {
      if (kind === "mic") await localParticipant.setMicrophoneEnabled(!isMicrophoneEnabled);
      if (kind === "cam") await localParticipant.setCameraEnabled(!isCameraEnabled);
      if (kind === "screen") await localParticipant.setScreenShareEnabled(!isScreenShareEnabled);
    } catch (err) {
      setNotice(`Không bật được thiết bị: ${err.message}`);
    }
  }

  function togglePanel(name) {
    setPanels((current) => ({ ...current, [name]: !current[name] }));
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
      setNotice("Đang ghi hình cuộc họp.");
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

  const showSide = panels.chat || panels.people;
  const insecure = !window.isSecureContext;

  return (
    <div className="room-layout">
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
        <span className="muted">Mã phòng: {meeting.code}</span>
        {recording && (
          <span className="rec-badge">
            <Circle size={10} fill="currentColor" /> REC
          </span>
        )}
        {notice && <span className="notice-inline">{notice}</span>}
        <div className="spacer" />
        {canRecord && (
          <button onClick={toggleRecording} disabled={busy} className={recording ? "danger" : ""}>
            {recording ? "Dừng ghi hình" : "Ghi hình"}
          </button>
        )}
        <button className="ghost" onClick={() => togglePanel("people")}>
          {panels.people ? "Ẩn người tham gia" : "Người tham gia"}
        </button>
        <button className="ghost" onClick={() => togglePanel("chat")}>
          {panels.chat ? "Ẩn chat" : "Hiện chat"}
        </button>
        {isHost && (
          <button className="danger" onClick={endMeeting} disabled={busy}>
            Kết thúc
          </button>
        )}
        <button className="ghost" onClick={leaveRoom} disabled={busy}>
          <LogOut size={16} /> Rời phòng
        </button>
      </div>
      <div className="room-body">
        <div className="video-area">
          <div className="stage">
            <GridLayout tracks={tracks}>
              <ParticipantTile />
            </GridLayout>
          </div>
          <div className="call-controls">
            <button
              type="button"
              className={isMicrophoneEnabled ? "media-btn" : "media-btn off"}
              onClick={() => toggleMedia("mic")}
              aria-pressed={isMicrophoneEnabled}
            >
              {isMicrophoneEnabled ? <Mic size={18} /> : <MicOff size={18} />}
              <span>{isMicrophoneEnabled ? "Tắt micro" : "Bật micro"}</span>
            </button>
            <button
              type="button"
              className={isCameraEnabled ? "media-btn" : "media-btn off"}
              onClick={() => toggleMedia("cam")}
              aria-pressed={isCameraEnabled}
            >
              {isCameraEnabled ? <Video size={18} /> : <VideoOff size={18} />}
              <span>{isCameraEnabled ? "Tắt camera" : "Bật camera"}</span>
            </button>
            <button
              type="button"
              className={isScreenShareEnabled ? "media-btn on" : "media-btn"}
              onClick={() => toggleMedia("screen")}
              aria-pressed={isScreenShareEnabled}
            >
              {isScreenShareEnabled ? <MonitorOff size={18} /> : <MonitorUp size={18} />}
              <span>{isScreenShareEnabled ? "Dừng chia sẻ" : "Chia sẻ màn hình"}</span>
            </button>
            <StartAudio label="Bấm để bật âm thanh" />
          </div>
        </div>
        {showSide && (
          <aside className="side">
            {panels.people && <Participants meetingCode={meeting.code} isHost={isHost} />}
            {panels.chat && <Chat meetingCode={meeting.code} />}
          </aside>
        )}
      </div>
      <RoomAudioRenderer />
    </div>
  );
}

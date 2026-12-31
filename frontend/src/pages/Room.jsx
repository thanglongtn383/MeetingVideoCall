import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { DisconnectReason } from "livekit-client";
import { LiveKitRoom, RoomAudioRenderer, VideoConference, useRoomContext } from "@livekit/components-react";
import { api } from "../lib/api.js";
import Chat from "../components/Chat.jsx";
import Participants from "../components/Participants.jsx";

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

export default function Room() {
  const { code } = useParams();
  const navigate = useNavigate();
  const [join, setJoin] = useState(null);
  const [error, setError] = useState("");
  const [ended, setEnded] = useState("");

  useEffect(() => {
    let cancelled = false;
    setJoin(null);
    setError("");
    setEnded("");
    api(`/meetings/${code}/join`, { method: "POST" })
      .then((data) => {
        if (!cancelled) setJoin(data);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [code]);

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
        onDisconnected={(reason) => setEnded(describeDisconnect(reason))}
        className="room-inner"
      >
        <RoomLayout meeting={join.meeting} isHost={join.is_host} />
      </LiveKitRoom>
    </div>
  );
}

function RoomLayout({ meeting, isHost }) {
  const room = useRoomContext();
  const [panels, setPanels] = useState({ chat: true, people: true });
  const [recordingId, setRecordingId] = useState(null);
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");

  function togglePanel(name) {
    setPanels((current) => ({ ...current, [name]: !current[name] }));
  }

  async function toggleRecording() {
    setBusy(true);
    setNotice("");
    try {
      if (recordingId) {
        await api(`/meetings/${meeting.code}/recordings/${recordingId}/stop`, { method: "POST" });
        setRecordingId(null);
        setNotice("Đã dừng ghi hình. Bản ghi sẽ được lưu trên máy chủ.");
      } else {
        const rec = await api(`/meetings/${meeting.code}/recordings`, { method: "POST" });
        setRecordingId(rec.id);
        setNotice("Đang ghi hình cuộc họp.");
      }
    } catch (err) {
      setNotice(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function endMeeting() {
    if (!window.confirm("Kết thúc cuộc họp cho tất cả mọi người?")) return;
    try {
      await api(`/meetings/${meeting.code}/end`, { method: "POST" });
    } catch (err) {
      setNotice(err.message);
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
        <span className="muted">Mã: {meeting.code}</span>
        {notice && <span className="notice-inline">{notice}</span>}
        <div className="spacer" />
        {isHost && (
          <button onClick={toggleRecording} disabled={busy}>
            {recordingId ? "Dừng ghi hình" : "Ghi hình"}
          </button>
        )}
        <button className="ghost" onClick={() => togglePanel("people")}>
          {panels.people ? "Ẩn người tham gia" : "Người tham gia"}
        </button>
        <button className="ghost" onClick={() => togglePanel("chat")}>
          {panels.chat ? "Ẩn chat" : "Hiện chat"}
        </button>
        {isHost && (
          <button className="danger" onClick={endMeeting}>
            Kết thúc
          </button>
        )}
        <button className="ghost" onClick={() => room.disconnect()}>
          Rời phòng
        </button>
      </div>
      <div className="room-body">
        <div className="stage">
          <VideoConference />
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

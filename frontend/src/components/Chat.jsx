import { useEffect, useRef, useState } from "react";
import { RoomEvent } from "livekit-client";
import { useRoomContext } from "@livekit/components-react";
import { api } from "../lib/api.js";
import { useAuth } from "../lib/auth.jsx";

const TOPIC = "chat";
const MAX_MESSAGES = 300;
const encoder = new TextEncoder();
const decoder = new TextDecoder();

function formatTime(value) {
  return new Date(value).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" });
}

function mergeMessages(items, incoming) {
  const seen = new Set(items.map((m) => m.id));
  const fresh = incoming.filter((m) => !seen.has(m.id));
  if (fresh.length === 0) return items;
  return [...items, ...fresh].sort((a, b) => a.id - b.id).slice(-MAX_MESSAGES);
}

export default function Chat({ meetingCode, locked = false }) {
  const room = useRoomContext();
  const { user } = useAuth();
  const [messages, setMessages] = useState([]);
  const [text, setText] = useState("");
  const [error, setError] = useState("");
  const [sending, setSending] = useState(false);
  const endRef = useRef(null);

  useEffect(() => {
    let cancelled = false;
    api(`/meetings/${meetingCode}/messages?limit=200`)
      .then((items) => {
        if (!cancelled) setMessages((prev) => mergeMessages(prev, items));
      })
      .catch((err) => {
        if (!cancelled) setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [meetingCode]);

  useEffect(() => {
    function onData(payload, _participant, _kind, topic) {
      if (topic !== TOPIC) return;
      try {
        const msg = JSON.parse(decoder.decode(payload));
        setMessages((items) => mergeMessages(items, [msg]));
      } catch {}
    }
    room.on(RoomEvent.DataReceived, onData);
    return () => room.off(RoomEvent.DataReceived, onData);
  }, [room]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages]);

  async function send(e) {
    e.preventDefault();
    const body = text.trim();
    if (!body || sending) return;
    setSending(true);
    setError("");
    try {
      const saved = await api(`/meetings/${meetingCode}/messages`, { method: "POST", body: { text: body } });
      setMessages((items) => mergeMessages(items, [saved]));
      setText("");
      await room.localParticipant.publishData(encoder.encode(JSON.stringify(saved)), {
        reliable: true,
        topic: TOPIC,
      });
    } catch (err) {
      setError(err.message);
    } finally {
      setSending(false);
    }
  }

  return (
    <aside className="chat">
      <div className="chat-messages">
        {error && <div className="chat-error">{error}</div>}
        {messages.map((m) => (
          <div key={m.id} className={m.sender_id === user?.id ? "msg mine" : "msg"}>
            <div className="msg-meta">
              {m.sender_name} · {formatTime(m.created_at)}
            </div>
            <div className="msg-text">{m.text}</div>
          </div>
        ))}
        <div ref={endRef} />
      </div>
      <form className="chat-input" onSubmit={send}>
        <input
          value={text}
          onChange={(e) => setText(e.target.value)}
          placeholder={locked ? "Người tổ chức đã khóa chat" : "Nhập tin nhắn..."}
          maxLength={1000}
          disabled={locked}
        />
        <button type="submit" disabled={locked || sending || !text.trim()}>
          Gửi
        </button>
      </form>
    </aside>
  );
}

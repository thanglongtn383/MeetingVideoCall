import { useEffect, useState } from "react";
import { api } from "../lib/api.js";
import "../notes.css";

function formatTime(value) {
  return new Date(value).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" });
}

export default function NotesPanel({ meetingCode }) {
  const [notes, setNotes] = useState([]);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    let alive = true;
    api(`/meetings/${meetingCode}/notes`)
      .then((data) => {
        if (alive) setNotes(data);
      })
      .catch((err) => {
        if (alive) setError(err.message);
      });
    return () => {
      alive = false;
    };
  }, [meetingCode]);

  async function addNote(e) {
    e.preventDefault();
    const value = text.trim();
    if (!value) return;
    setBusy(true);
    setError("");
    try {
      const note = await api(`/meetings/${meetingCode}/notes`, { method: "POST", body: { text: value } });
      setNotes((items) => [...items, note]);
      setText("");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function removeNote(id) {
    setError("");
    try {
      await api(`/meetings/${meetingCode}/notes/${id}`, { method: "DELETE" });
      setNotes((items) => items.filter((n) => n.id !== id));
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <section className="notes-panel">
      <header className="notes-head">
        <strong>Ghi chú của tôi</strong>
        <span className="muted">Chỉ bạn xem được</span>
      </header>
      <div className="notes-list">
        {notes.length === 0 && <div className="muted">Chưa có ghi chú. Ghi lại ý chính ngay trong lúc họp.</div>}
        {notes.map((note) => (
          <article key={note.id} className="note-item">
            <div className="note-text">{note.text}</div>
            <div className="note-meta">
              <span className="muted">{formatTime(note.created_at)}</span>
              <button type="button" className="ghost note-delete" onClick={() => removeNote(note.id)}>
                Xóa
              </button>
            </div>
          </article>
        ))}
      </div>
      <form className="notes-form" onSubmit={addNote}>
        <textarea
          value={text}
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter" && (e.ctrlKey || e.metaKey)) {
              addNote(e);
            }
          }}
          placeholder="Nhập ghi chú (Ctrl+Enter để thêm)"
          maxLength={2000}
          rows={3}
        />
        {error && <div className="error">{error}</div>}
        <button type="submit" disabled={busy || !text.trim()}>
          Thêm ghi chú
        </button>
      </form>
    </section>
  );
}

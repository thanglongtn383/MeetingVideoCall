import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Download, Plus, Trash2 } from "lucide-react";
import { api, apiBlob } from "../lib/api.js";
import "../notes.css";

function toForm(data) {
  return {
    summary: data.summary,
    discussion: data.discussion,
    decisions: data.decisions,
    actions: data.actions.map((a) => ({ task: a.task, owner: a.owner, due_date: a.due_date, done: a.done })),
  };
}

function emptyAction() {
  return { task: "", owner: "", due_date: "", done: false };
}

export default function Minutes() {
  const { code } = useParams();
  const [data, setData] = useState(null);
  const [form, setForm] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let alive = true;
    api(`/meetings/${code}/minutes`)
      .then((result) => {
        if (!alive) return;
        setData(result);
        setForm(toForm(result));
      })
      .catch((err) => {
        if (alive) setError(err.message);
      });
    return () => {
      alive = false;
    };
  }, [code]);

  function setField(field, value) {
    setForm((current) => ({ ...current, [field]: value }));
  }

  function setAction(index, patch) {
    setForm((current) => ({
      ...current,
      actions: current.actions.map((a, i) => (i === index ? { ...a, ...patch } : a)),
    }));
  }

  function removeAction(index) {
    setForm((current) => ({ ...current, actions: current.actions.filter((_, i) => i !== index) }));
  }

  function addAction() {
    setForm((current) => ({ ...current, actions: [...current.actions, emptyAction()] }));
  }

  async function save(e) {
    e.preventDefault();
    setBusy(true);
    setError("");
    setNotice("");
    try {
      const body = {
        summary: form.summary,
        discussion: form.discussion,
        decisions: form.decisions,
        actions: form.actions
          .filter((a) => a.task.trim())
          .map((a) => ({ task: a.task.trim(), owner: a.owner.trim(), due_date: a.due_date, done: a.done })),
      };
      const saved = await api(`/meetings/${code}/minutes`, { method: "PUT", body });
      setData(saved);
      setForm(toForm(saved));
      setNotice("Đã lưu biên bản.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function exportDocx() {
    setError("");
    try {
      const blob = await apiBlob(`/meetings/${code}/minutes/export`);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `bien-ban-${code}.docx`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      URL.revokeObjectURL(url);
    } catch (err) {
      setError(err.message);
    }
  }

  if (error && !data) {
    return (
      <div className="minutes-page">
        <div className="error">{error}</div>
        <Link to="/">Về trang chủ</Link>
      </div>
    );
  }
  if (!data || !form) return <div className="center">Đang tải...</div>;

  const editable = data.can_edit;
  const updatedText = data.updated_at
    ? `Cập nhật ${new Date(data.updated_at).toLocaleString("vi-VN")}${data.updated_by_name ? ` bởi ${data.updated_by_name}` : ""}`
    : "Chưa có biên bản";

  return (
    <div className="minutes-page">
      <header className="minutes-head">
        <div>
          <h1>Biên bản: {data.meeting_title}</h1>
          <div className="muted">
            Mã phòng: <span className="code-chip">{data.meeting_code}</span> · {updatedText}
          </div>
        </div>
        <div className="row-actions">
          <button type="button" className="ghost" onClick={exportDocx}>
            <Download size={16} /> Tải .docx
          </button>
          <Link className="button-link ghost" to={`/room/${data.meeting_code}`}>
            Vào phòng
          </Link>
        </div>
      </header>

      {error && <div className="error">{error}</div>}
      {notice && <div className="notice">{notice}</div>}

      {editable ? (
        <form className="card stack" onSubmit={save}>
          <label>
            Tóm tắt
            <textarea rows={3} maxLength={4000} value={form.summary} onChange={(e) => setField("summary", e.target.value)} />
          </label>
          <label>
            Nội dung thảo luận
            <textarea rows={6} maxLength={8000} value={form.discussion} onChange={(e) => setField("discussion", e.target.value)} />
          </label>
          <label>
            Kết luận / quyết định
            <textarea rows={4} maxLength={4000} value={form.decisions} onChange={(e) => setField("decisions", e.target.value)} />
          </label>

          <div className="stack">
            <div className="strong">Công việc cần thực hiện</div>
            {form.actions.length === 0 && <div className="muted">Chưa có công việc nào.</div>}
            {form.actions.map((action, index) => (
              <div key={index} className="action-row">
                <input
                  className="action-task"
                  aria-label="Công việc"
                  placeholder="Công việc"
                  maxLength={500}
                  value={action.task}
                  onChange={(e) => setAction(index, { task: e.target.value })}
                />
                <input
                  aria-label="Người phụ trách"
                  placeholder="Người phụ trách"
                  maxLength={100}
                  value={action.owner}
                  onChange={(e) => setAction(index, { owner: e.target.value })}
                />
                <input
                  aria-label="Hạn"
                  type="date"
                  value={action.due_date}
                  onChange={(e) => setAction(index, { due_date: e.target.value })}
                />
                <label className="action-done">
                  <input type="checkbox" checked={action.done} onChange={(e) => setAction(index, { done: e.target.checked })} />
                  Xong
                </label>
                <button type="button" className="ghost icon-only" aria-label="Xóa công việc" onClick={() => removeAction(index)}>
                  <Trash2 size={16} />
                </button>
              </div>
            ))}
            <div>
              <button type="button" className="ghost" onClick={addAction}>
                <Plus size={16} /> Thêm công việc
              </button>
            </div>
          </div>

          <div>
            <button type="submit" disabled={busy}>
              Lưu biên bản
            </button>
          </div>
        </form>
      ) : (
        <article className="card stack">
          <MinutesBlock title="Tóm tắt" text={data.summary} />
          <MinutesBlock title="Nội dung thảo luận" text={data.discussion} />
          <MinutesBlock title="Kết luận / quyết định" text={data.decisions} />
          <div className="stack">
            <div className="strong">Công việc cần thực hiện</div>
            {data.actions.length === 0 && <div className="muted">Chưa có công việc nào.</div>}
            {data.actions.map((a) => (
              <div key={a.id} className="action-view">
                <span className={a.done ? "done" : ""}>{a.task}</span>
                <span className="muted">
                  {a.owner || "Chưa phân công"}
                  {a.due_date ? ` · Hạn ${a.due_date}` : ""}
                  {a.done ? " · Xong" : ""}
                </span>
              </div>
            ))}
          </div>
        </article>
      )}
    </div>
  );
}

function MinutesBlock({ title, text }) {
  return (
    <div className="stack">
      <div className="strong">{title}</div>
      <div className="minutes-text">{text || "(Không có)"}</div>
    </div>
  );
}

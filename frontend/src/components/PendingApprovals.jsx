import { useCallback, useEffect, useState } from "react";
import { Check, X } from "lucide-react";
import { api } from "../lib/api.js";
import { useRealtime } from "../lib/realtime.js";

export default function PendingApprovals() {
  const [items, setItems] = useState([]);
  const [error, setError] = useState("");

  const load = useCallback(() => {
    api("/join-requests/pending")
      .then(setItems)
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleEvent = useCallback(
    (msg) => {
      if (msg.type === "join_request") load();
    },
    [load]
  );
  useRealtime(handleEvent);

  async function decide(id, action) {
    setError("");
    try {
      await api(`/join-requests/${id}/${action}`, { method: "POST" });
      load();
    } catch (err) {
      setError(err.message);
    }
  }

  if (items.length === 0 && !error) return null;

  return (
    <section className="card">
      <h2>Yêu cầu vào phòng chờ duyệt ({items.length})</h2>
      {error && <div className="error">{error}</div>}
      <ul className="list">
        {items.map((item) => (
          <li key={item.id} className="list-item">
            <div>
              <div className="strong">{item.requester.display_name}</div>
              <div className="muted">
                muốn vào "{item.meeting_title}" · mã {item.meeting_code}
              </div>
            </div>
            <div className="row">
              <button type="button" onClick={() => decide(item.id, "approve")}>
                <Check size={16} /> Duyệt
              </button>
              <button type="button" className="ghost" onClick={() => decide(item.id, "deny")}>
                <X size={16} /> Từ chối
              </button>
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}

import { useEffect, useRef } from "react";
import { Clock } from "lucide-react";
import { api } from "../lib/api.js";

export default function AccessWaiter({ requestId, onApproved, onDenied }) {
  const callbacks = useRef({ onApproved, onDenied });
  callbacks.current = { onApproved, onDenied };

  useEffect(() => {
    if (!requestId) return undefined;
    let active = true;

    async function check() {
      try {
        const result = await api(`/join-requests/${requestId}`);
        if (!active) return;
        if (result.status === "approved") {
          active = false;
          callbacks.current.onApproved(result);
        } else if (result.status === "denied") {
          active = false;
          callbacks.current.onDenied(result);
        }
      } catch {}
    }

    check();
    const timer = setInterval(check, 3000);
    return () => {
      active = false;
      clearInterval(timer);
    };
  }, [requestId]);

  return (
    <div className="waiting-card">
      <Clock size={22} />
      <div>
        <div className="strong">Đang chờ trưởng phòng phê duyệt</div>
        <div className="muted">Bạn không nằm trong danh sách mời. Trang sẽ tự vào phòng khi được duyệt.</div>
      </div>
    </div>
  );
}

import { useCallback, useEffect, useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth.jsx";

import { api } from "../lib/api.js";
import { connectRealtime, disconnectRealtime, useRealtime } from "../lib/realtime.js";
import { newId } from "../lib/id.js";

export default function Layout() {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [toasts, setToasts] = useState([]);

  useEffect(() => {
    connectRealtime();
    return () => disconnectRealtime();
  }, []);

  const dismiss = useCallback((id) => {
    setToasts((items) => items.filter((t) => t.id !== id));
  }, []);

  const pushToast = useCallback(
    (toast) => {
      const id = newId();
      setToasts((items) => [...items, { ...toast, id }]);
      if (!toast.call) setTimeout(() => dismiss(id), 7000);
    },
    [dismiss]
  );

  const handleEvent = useCallback(
    (msg) => {
      const d = msg.data || {};
      switch (msg.type) {
        case "friend_request":
          pushToast({ text: `${d.from} vừa gửi lời mời kết bạn`, to: "/friends" });
          break;
        case "friend_accepted":
          pushToast({ text: `${d.by} đã chấp nhận lời mời kết bạn` });
          break;
        case "meeting_invite":
          pushToast({ text: `${d.host} mời bạn vào "${d.title}"`, to: `/room/${d.code}` });
          break;
        case "call_invite":
          pushToast({ text: `${d.caller} đang gọi cho bạn`, call: d.code });
          break;
        case "call_declined":
          pushToast({ text: `${d.by} đã từ chối cuộc gọi` });
          break;
        default:
          break;
      }
    },
    [pushToast]
  );

  useRealtime(handleEvent);

  async function declineCall(toast) {
    dismiss(toast.id);
    try {
      await api(`/calls/${toast.call}/decline`, { method: "POST" });
    } catch {}
  }

  function acceptCall(toast) {
    dismiss(toast.id);
    navigate(`/room/${toast.call}`);
  }

  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="brand">MeetHub</Link>
        <nav className="nav">
          <NavLink to="/">Cuộc họp</NavLink>
          <NavLink to="/friends">Bạn bè</NavLink>
          <NavLink to="/account">Tài khoản</NavLink>
          {user?.is_admin && <NavLink to="/admin">Quản trị</NavLink>}
        </nav>
        <div className="userbox">
          <span>{user?.display_name}</span>
          <button
            className="ghost"
            onClick={() => {
              logout();
              navigate("/login");
            }}
          >
            Đăng xuất
          </button>
        </div>
      </header>

      <main className="content">
        <Outlet />
      </main>

      <div className="toasts">
        {toasts.map((t) => (
          <div key={t.id} className="toast">
            <span>{t.text}</span>
            {t.call && (
              <div className="toast-actions">
                <button onClick={() => acceptCall(t)}>Nhận cuộc gọi</button>
                <button className="ghost" onClick={() => declineCall(t)}>
                  Từ chối
                </button>
              </div>
            )}
            {t.to && !t.call && (
              <button
                onClick={() => {
                  dismiss(t.id);
                  navigate(t.to);
                }}
              >
                Mở
              </button>
            )}
          </div>
        ))}
      </div>
    </div>
  );
}

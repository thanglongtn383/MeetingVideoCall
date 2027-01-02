import { useCallback, useEffect, useState } from "react";
import { Link, NavLink, Outlet, useNavigate } from "react-router-dom";
import { Film, LogOut, ShieldCheck, UserRound, Users, Video } from "lucide-react";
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
    (toast, sticky = false) => {
      const id = newId();
      setToasts((items) => [...items, { ...toast, id }]);
      if (!sticky) setTimeout(() => dismiss(id), 7000);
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
        case "meeting_reminder": {
          const time = d.start ? new Date(d.start).toLocaleTimeString("vi-VN", { hour: "2-digit", minute: "2-digit" }) : "";
          pushToast({
            text: `Sắp đến giờ họp "${d.title}"${time ? ` lúc ${time}` : ""} (còn ${d.minutes} phút)`,
            to: `/room/${d.code}`,
          });
          break;
        }
        case "call_invite":
          pushToast({ text: `${d.caller} đang gọi cho bạn`, call: d.code }, true);
          break;
        case "call_declined":
          pushToast({ text: `${d.by} đã từ chối cuộc gọi` });
          break;
        case "join_request":
          pushToast({ text: `${d.requester} xin vào "${d.meeting_title}"`, joinRequest: d.id }, true);
          break;
        case "join_request_decided":
          pushToast({
            text:
              d.status === "approved"
                ? `Yêu cầu vào phòng ${d.meeting_code} đã được duyệt`
                : `Yêu cầu vào phòng ${d.meeting_code} đã bị từ chối`,
            to: d.status === "approved" ? `/room/${d.meeting_code}` : undefined,
          });
          break;
        case "registration_pending":
          pushToast({ text: `${d.display_name} (@${d.username}) vừa đăng ký, chờ phê duyệt`, to: "/admin/approvals" });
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

  async function decideJoin(toast, action) {
    dismiss(toast.id);
    try {
      await api(`/join-requests/${toast.joinRequest}/${action}`, { method: "POST" });
    } catch {}
  }

  const navItems = [
    { to: "/", label: "Cuộc họp", short: "Họp", icon: Video, end: true },
    { to: "/friends", label: "Bạn bè", short: "Bạn bè", icon: Users },
    { to: "/recordings", label: "Video đã lưu", short: "Video", icon: Film },
    { to: "/account", label: "Tài khoản", short: "Tài khoản", icon: UserRound },
  ];

  if (user?.is_admin) {
    navItems.push({ to: "/admin", label: "Quản trị", short: "Quản trị", icon: ShieldCheck });
  }

  return (
    <div className="app">
      <header className="topbar">
        <Link to="/" className="brand">
          <span className="brand-mark">
            <Video size={16} />
          </span>
          <span>MeetHub</span>
        </Link>
        <nav className="nav">
          {navItems.map(({ to, label, icon: Icon, end }) => (
            <NavLink key={to} to={to} end={end}>
              <Icon size={17} />
              <span>{label}</span>
            </NavLink>
          ))}
        </nav>
        <div className="userbox">
          <span className="avatar" aria-hidden="true">
            {(user?.display_name || "?").trim().charAt(0).toUpperCase()}
          </span>
          <span className="userbox-name">{user?.display_name}</span>
          <button
            className="ghost icon-only"
            title="Đăng xuất"
            aria-label="Đăng xuất"
            onClick={() => {
              logout();
              navigate("/login");
            }}
          >
            <LogOut size={17} />
            <span>Đăng xuất</span>
          </button>
        </div>
      </header>

      <main className="content">
        <Outlet />
      </main>

      <nav className="tabbar" aria-label="Menu chính" style={{ "--tabs": navItems.length }}>
        {navItems.map(({ to, short, icon: Icon, end }) => (
          <NavLink key={to} to={to} end={end}>
            <span className="tab-icon">
              <Icon size={20} />
            </span>
            <span className="tab-label">{short}</span>
          </NavLink>
        ))}
      </nav>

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
            {t.joinRequest && (
              <div className="toast-actions">
                <button onClick={() => decideJoin(t, "approve")}>Duyệt</button>
                <button className="ghost" onClick={() => decideJoin(t, "deny")}>
                  Từ chối
                </button>
              </div>
            )}
            {t.to && !t.call && !t.joinRequest && (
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

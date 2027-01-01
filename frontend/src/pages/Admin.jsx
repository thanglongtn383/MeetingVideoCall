import { NavLink, Outlet } from "react-router-dom";
import { LogIn, Network, PhoneCall, SlidersHorizontal, UserCheck, Users } from "lucide-react";

const TABS = [
  { to: "settings", label: "Cấu hình hệ thống", icon: SlidersHorizontal },
  { to: "users", label: "Tài khoản", icon: Users },
  { to: "approvals", label: "Phê duyệt đăng ký", icon: UserCheck },
  { to: "org", label: "Cơ cấu tổ chức", icon: Network },
  { to: "login-logs", label: "Nhật ký đăng nhập", icon: LogIn },
  { to: "call-logs", label: "Nhật ký cuộc gọi", icon: PhoneCall },
];

export default function Admin() {
  return (
    <div className="admin">
      <nav className="admin-subnav">
        {TABS.map(({ to, label, icon: Icon }) => (
          <NavLink key={to} to={to}>
            <Icon size={16} />
            <span>{label}</span>
          </NavLink>
        ))}
      </nav>
      <Outlet />
    </div>
  );
}

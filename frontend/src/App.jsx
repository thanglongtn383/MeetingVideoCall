import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./lib/auth.jsx";
import Layout from "./components/Layout.jsx";
import AuthPage from "./pages/AuthPage.jsx";
import Account from "./pages/Account.jsx";
import Admin from "./pages/Admin.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Friends from "./pages/Friends.jsx";
import Minutes from "./pages/Minutes.jsx";
import Recordings from "./pages/Recordings.jsx";
import Room from "./pages/Room.jsx";
import SettingsPage from "./pages/admin/SettingsPage.jsx";
import UsersPage from "./pages/admin/UsersPage.jsx";
import ApprovalsPage from "./pages/admin/ApprovalsPage.jsx";
import OrgPage from "./pages/admin/OrgPage.jsx";
import LoginLogsPage from "./pages/admin/LoginLogsPage.jsx";
import CallLogsPage from "./pages/admin/CallLogsPage.jsx";

function RequireAuth({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <div className="center">Đang tải...</div>;
  if (!user) return <Navigate to="/login" replace />;
  return children;
}

function RequireAdmin({ children }) {
  const { user } = useAuth();
  if (!user?.is_admin) return <Navigate to="/" replace />;
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<AuthPage mode="login" />} />
      <Route path="/register" element={<AuthPage mode="register" />} />
      <Route
        element={
          <RequireAuth>
            <Layout />
          </RequireAuth>
        }
      >
        <Route index element={<Dashboard />} />
        <Route path="friends" element={<Friends />} />
        <Route path="room/:code" element={<Room />} />
        <Route path="meetings/:code/minutes" element={<Minutes />} />
        <Route path="recordings" element={<Recordings />} />
        <Route path="account" element={<Account />} />
        <Route
          path="admin"
          element={
            <RequireAdmin>
              <Admin />
            </RequireAdmin>
          }
        >
          <Route index element={<Navigate to="settings" replace />} />
          <Route path="settings" element={<SettingsPage />} />
          <Route path="users" element={<UsersPage />} />
          <Route path="approvals" element={<ApprovalsPage />} />
          <Route path="org" element={<OrgPage />} />
          <Route path="login-logs" element={<LoginLogsPage />} />
          <Route path="call-logs" element={<CallLogsPage />} />
        </Route>
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}

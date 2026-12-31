import { useEffect, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth.jsx";
import { api } from "../lib/api.js";

export default function AuthPage({ mode }) {
  const isRegister = mode === "register";
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ username: "", display_name: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [allowRegister, setAllowRegister] = useState(true);

  useEffect(() => {
    api("/auth/options")
      .then((options) => setAllowRegister(options.allow_self_register))
      .catch(() => {});
  }, []);

  if (user) return <Navigate to="/" replace />;

  if (isRegister && !allowRegister) {
    return (
      <div className="auth-page">
        <div className="card auth-card">
          <h1>Đăng ký</h1>
          <p className="muted">
            Tự đăng ký tài khoản đã bị tắt. Vui lòng liên hệ quản trị viên để được cấp tài khoản.
          </p>
          <p className="muted">
            <Link to="/login">Về trang đăng nhập</Link>
          </p>
        </div>
      </div>
    );
  }

  function update(e) {
    setForm({ ...form, [e.target.name]: e.target.value });
  }

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      if (isRegister) await register(form);
      else await login(form.username, form.password);
      navigate("/", { replace: true });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-page">
      <form className="card auth-card" onSubmit={submit}>
        <h1>{isRegister ? "Tạo tài khoản" : "Đăng nhập"}</h1>
        <label>
          Tên đăng nhập
          <input name="username" value={form.username} onChange={update} required minLength={isRegister ? 3 : 1} autoComplete="username" />
        </label>
        {isRegister && (
          <label>
            Tên hiển thị
            <input name="display_name" value={form.display_name} onChange={update} required maxLength={100} />
          </label>
        )}
        <label>
          Mật khẩu
          <input
            type="password"
            name="password"
            value={form.password}
            onChange={update}
            required
            minLength={isRegister ? 8 : 1}
            autoComplete={isRegister ? "new-password" : "current-password"}
          />
        </label>
        {error && <div className="error">{error}</div>}
        <button type="submit" disabled={busy}>
          {busy ? "Đang xử lý..." : isRegister ? "Đăng ký" : "Đăng nhập"}
        </button>
        {allowRegister && (
          <p className="muted">
            {isRegister ? (
              <>Đã có tài khoản? <Link to="/login">Đăng nhập</Link></>
            ) : (
              <>Chưa có tài khoản? <Link to="/register">Đăng ký</Link></>
            )}
          </p>
        )}
      </form>
    </div>
  );
}

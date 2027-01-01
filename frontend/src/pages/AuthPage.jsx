import { useEffect, useMemo, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { useAuth } from "../lib/auth.jsx";
import { api } from "../lib/api.js";
import { unitOptions } from "../lib/org.js";

export default function AuthPage({ mode }) {
  const isRegister = mode === "register";
  const { user, login, register } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ username: "", display_name: "", phone: "", unit_id: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [options, setOptions] = useState({ allow_self_register: true, company_name: "MeetHub" });
  const [units, setUnits] = useState([]);
  const [pendingMessage, setPendingMessage] = useState("");

  useEffect(() => {
    api("/auth/options")
      .then(setOptions)
      .catch(() => {});
    api("/auth/units")
      .then(setUnits)
      .catch(() => {});
  }, []);

  const choices = useMemo(() => unitOptions(units), [units]);

  if (user) return <Navigate to="/" replace />;

  if (isRegister && !options.allow_self_register) {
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
      if (isRegister) {
        const result = await register({ ...form, unit_id: Number(form.unit_id) });
        if (result.status === "pending") {
          setPendingMessage(result.message);
          return;
        }
        navigate("/", { replace: true });
      } else {
        await login(form.username, form.password);
        navigate("/", { replace: true });
      }
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  if (pendingMessage) {
    return (
      <div className="auth-page">
        <div className="card auth-card">
          <h1>Đăng ký thành công</h1>
          <p className="notice-inline">{pendingMessage}</p>
          <p className="muted">
            <Link to="/login">Về trang đăng nhập</Link>
          </p>
        </div>
      </div>
    );
  }

  return (
    <div className="auth-page">
      <form className="card auth-card" onSubmit={submit}>
        <h1>{options.company_name}</h1>
        <h2 className="auth-title">{isRegister ? "Tạo tài khoản" : "Đăng nhập"}</h2>
        <label>
          Tên đăng nhập
          <input name="username" value={form.username} onChange={update} required minLength={isRegister ? 3 : 1} autoComplete="username" />
        </label>
        {isRegister && (
          <>
            <label>
              Họ và tên
              <input name="display_name" value={form.display_name} onChange={update} required maxLength={100} />
            </label>
            <label>
              Số điện thoại
              <input name="phone" inputMode="tel" value={form.phone} onChange={update} required placeholder="0901234567" />
            </label>
            <label>
              Phòng ban / cơ quan
              <select name="unit_id" value={form.unit_id} onChange={update} required>
                <option value="">-- Chọn đơn vị --</option>
                {choices.map((u) => (
                  <option key={u.id} value={u.id}>
                    {u.label}
                  </option>
                ))}
              </select>
            </label>
          </>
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
        {options.allow_self_register && (
          <p className="muted">
            {isRegister ? (
              <>
                Đã có tài khoản? <Link to="/login">Đăng nhập</Link>
              </>
            ) : (
              <>
                Chưa có tài khoản? <Link to="/register">Đăng ký</Link>
              </>
            )}
          </p>
        )}
      </form>
    </div>
  );
}

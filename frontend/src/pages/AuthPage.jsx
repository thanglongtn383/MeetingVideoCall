import { useEffect, useMemo, useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";
import { Film, ShieldCheck, Users, Video } from "lucide-react";
import { useAuth } from "../lib/auth.jsx";
import { api, clearFlashMessage, peekFlashMessage } from "../lib/api.js";
import { unitOptions } from "../lib/org.js";

function AuthShell({ companyName, title, children }) {
  return (
    <div className="auth-shell">
      <aside className="auth-hero">
        <div className="auth-brand-row">
          <span className="brand-mark large">
            <Video size={22} />
          </span>
          <span className="auth-brand">{companyName}</span>
        </div>
        <div className="auth-hero-body">
          <h2>Họp trực tuyến an toàn ngay trong cơ quan</h2>
          <p>Gọi video, chia sẻ màn hình và quản lý cuộc họp theo phòng ban, chạy hoàn toàn trong mạng nội bộ.</p>
          <ul className="auth-features">
            <li>
              <span>
                <Users size={18} />
              </span>
              Mời và kết bạn theo cơ cấu tổ chức
            </li>
            <li>
              <span>
                <ShieldCheck size={18} />
              </span>
              Tài khoản do quản trị viên phê duyệt
            </li>
            <li>
              <span>
                <Film size={18} />
              </span>
              Video ghi hình chỉ người quay mới xem được
            </li>
          </ul>
        </div>
        <p className="auth-hero-foot">Hoạt động trong mạng LAN, không cần internet</p>
      </aside>
      <section className="auth-panel">
        <div className="auth-form-wrap">
          <h1 className="auth-title">{title}</h1>
          {children}
        </div>
      </section>
    </div>
  );
}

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
  const [sessionNotice] = useState(() => peekFlashMessage());

  useEffect(() => {
    clearFlashMessage();
  }, []);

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
      <AuthShell companyName={options.company_name} title="Đăng ký">
        <p className="muted">
          Tự đăng ký tài khoản đã bị tắt. Vui lòng liên hệ quản trị viên để được cấp tài khoản.
        </p>
        <p className="auth-switch">
          <Link to="/login">Về trang đăng nhập</Link>
        </p>
      </AuthShell>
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
      <AuthShell companyName={options.company_name} title="Đăng ký thành công">
        <p className="notice-inline">{pendingMessage}</p>
        <p className="auth-switch">
          <Link to="/login">Về trang đăng nhập</Link>
        </p>
      </AuthShell>
    );
  }

  return (
    <AuthShell companyName={options.company_name} title={isRegister ? "Tạo tài khoản" : "Chào mừng trở lại"}>
      <form className="auth-form" onSubmit={submit}>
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
        {sessionNotice && <div className="error">{sessionNotice}</div>}
        {error && <div className="error">{error}</div>}
        <button type="submit" className="auth-submit" disabled={busy}>
          {busy ? "Đang xử lý..." : isRegister ? "Đăng ký" : "Đăng nhập"}
        </button>
        {options.allow_self_register && (
          <p className="auth-switch">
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
    </AuthShell>
  );
}

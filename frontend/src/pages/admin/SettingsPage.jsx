import { useEffect, useState } from "react";
import { api } from "../../lib/api.js";

function Switch({ label, checked, onChange }) {
  return (
    <label className="switch-row">
      <span>{label}</span>
      <span className="switch">
        <input type="checkbox" checked={checked} onChange={(e) => onChange(e.target.checked)} />
        <span className="slider" />
      </span>
    </label>
  );
}

export default function SettingsPage() {
  const [form, setForm] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api("/admin/settings").then(setForm).catch((err) => setError(err.message));
  }, []);

  function update(name, value) {
    setForm((current) => ({ ...current, [name]: value }));
  }

  async function save(e) {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const saved = await api("/admin/settings", {
        method: "PUT",
        body: {
          company_name: form.company_name.trim(),
          allow_self_register: form.allow_self_register,
          require_registration_approval: form.require_registration_approval,
          login_max_failures: Number(form.login_max_failures),
          login_lock_minutes: Number(form.login_lock_minutes),
          max_devices: Number(form.max_devices),
          reminder_minutes: Number(form.reminder_minutes),
          recording_enabled: form.recording_enabled,
          recording_retention_days: Number(form.recording_retention_days),
        },
      });
      setForm(saved);
      setNotice("Đã lưu cấu hình.");
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function purge() {
    if (!window.confirm("Xóa ngay toàn bộ video đã quá số ngày lưu đã cài đặt? Hành động này không thể hoàn tác.")) return;
    setError("");
    setNotice("");
    try {
      const result = await api("/admin/recordings/purge", { method: "POST" });
      setNotice(`Đã xóa ${result.deleted} video quá hạn.`);
    } catch (err) {
      setError(err.message);
    }
  }

  if (!form) return <div className="card">{error || "Đang tải..."}</div>;

  return (
    <form className="card stack narrow-form" onSubmit={save}>
      <h2>Thông tin doanh nghiệp</h2>
      <label>
        Tên cơ quan / doanh nghiệp
        <input value={form.company_name} onChange={(e) => update("company_name", e.target.value)} required maxLength={100} />
      </label>

      <h2>Đăng ký tài khoản</h2>
      <Switch
        label="Cho phép người dùng tự đăng ký"
        checked={form.allow_self_register}
        onChange={(v) => update("allow_self_register", v)}
      />
      <Switch
        label="Đăng ký cần quản trị viên phê duyệt"
        checked={form.require_registration_approval}
        onChange={(v) => update("require_registration_approval", v)}
      />

      <h2>Bảo mật đăng nhập</h2>
      <label>
        Số lần sai tối đa trước khi khóa tạm thời
        <input
          type="number"
          min={1}
          max={50}
          value={form.login_max_failures}
          onChange={(e) => update("login_max_failures", e.target.value)}
          required
        />
      </label>
      <label>
        Thời gian khóa tạm thời (phút)
        <input
          type="number"
          min={1}
          max={1440}
          value={form.login_lock_minutes}
          onChange={(e) => update("login_lock_minutes", e.target.value)}
          required
        />
      </label>
      <label>
        Số thiết bị đăng nhập tối đa cùng lúc mỗi tài khoản
        <input
          type="number"
          min={0}
          max={20}
          value={form.max_devices}
          onChange={(e) => update("max_devices", e.target.value)}
          required
        />
        <span className="muted">
          Nhập 0 để không giới hạn. Khi vượt quá, thiết bị đăng nhập lâu nhất sẽ bị đăng xuất. Thay đổi này áp dụng từ lần đăng nhập tiếp theo.
        </span>
      </label>
      <label>
        Nhắc lịch trước giờ họp (phút)
        <input
          type="number"
          min={0}
          max={1440}
          value={form.reminder_minutes}
          onChange={(e) => update("reminder_minutes", e.target.value)}
          required
        />
        <span className="muted">
          Người tổ chức và người được mời nhận thông báo trước giờ họp theo số phút này. Nhập 0 để tắt nhắc lịch.
        </span>
      </label>

      <h2>Ghi hình</h2>
      <Switch
        label="Cho phép mọi thành viên ghi hình cuộc họp và quay màn hình"
        checked={form.recording_enabled}
        onChange={(v) => update("recording_enabled", v)}
      />
      <label>
        Tự động xóa video đã lưu sau (ngày)
        <input
          type="number"
          min={0}
          max={3650}
          value={form.recording_retention_days}
          onChange={(e) => update("recording_retention_days", e.target.value)}
          required
        />
        <span className="muted">Nhập 0 để giữ video mãi mãi. Hệ thống tự kiểm tra và xóa mỗi giờ.</span>
      </label>
      <div className="row">
        <button type="button" className="ghost" onClick={purge}>
          Xóa ngay video quá hạn
        </button>
      </div>

      {error && <div className="error">{error}</div>}
      {notice && <div className="notice-inline">{notice}</div>}
      <div>
        <button type="submit" disabled={busy}>
          {busy ? "Đang lưu..." : "Lưu cấu hình"}
        </button>
      </div>
    </form>
  );
}

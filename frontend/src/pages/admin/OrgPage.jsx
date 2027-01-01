import { useCallback, useEffect, useMemo, useState } from "react";
import { api } from "../../lib/api.js";
import { buildTree, descendantIds, unitOptions } from "../../lib/org.js";
import OrgTree from "../../components/OrgTree.jsx";

const EMPTY_NEW = { name: "", kind: "dept", parent_id: "" };

export default function OrgPage() {
  const [flat, setFlat] = useState([]);
  const [members, setMembers] = useState([]);
  const [selectedId, setSelectedId] = useState(null);
  const [newForm, setNewForm] = useState(EMPTY_NEW);
  const [editForm, setEditForm] = useState(null);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  const tree = useMemo(() => buildTree(flat), [flat]);
  const options = useMemo(() => unitOptions(flat), [flat]);
  const selected = flat.find((u) => u.id === selectedId) || null;

  const loadUnits = useCallback(() => {
    return api("/admin/org")
      .then(setFlat)
      .catch((err) => setError(err.message));
  }, []);

  useEffect(() => {
    loadUnits();
  }, [loadUnits]);

  useEffect(() => {
    if (selectedId == null) {
      setMembers([]);
      return;
    }
    api(`/org/members?unit_id=${selectedId}`)
      .then(setMembers)
      .catch((err) => setError(err.message));
  }, [selectedId]);

  useEffect(() => {
    if (selected) {
      setEditForm({
        name: selected.name,
        kind: selected.kind,
        parent_id: selected.parent_id != null ? String(selected.parent_id) : "",
      });
    } else {
      setEditForm(null);
    }
  }, [selected?.id, selected?.name, selected?.kind, selected?.parent_id]);

  const parentChoices = useMemo(() => {
    if (!selected) return options;
    const banned = descendantIds(flat, selected.id);
    return options.filter((o) => !banned.has(o.id));
  }, [options, flat, selected]);

  function refreshAll() {
    loadUnits();
    if (selectedId != null) {
      api(`/org/members?unit_id=${selectedId}`)
        .then(setMembers)
        .catch(() => {});
    }
  }

  async function createUnit(e) {
    e.preventDefault();
    setError("");
    setNotice("");
    setBusy(true);
    try {
      const created = await api("/admin/org", {
        method: "POST",
        body: {
          name: newForm.name.trim(),
          kind: newForm.kind,
          parent_id: newForm.parent_id ? Number(newForm.parent_id) : null,
        },
      });
      setNewForm(EMPTY_NEW);
      setNotice(`Đã tạo "${created.name}".`);
      setSelectedId(created.id);
      loadUnits();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function saveUnit(e) {
    e.preventDefault();
    if (!selected) return;
    setError("");
    setNotice("");
    setBusy(true);
    try {
      await api(`/admin/org/${selected.id}`, {
        method: "PATCH",
        body: {
          name: editForm.name.trim(),
          kind: editForm.kind,
          parent_id: editForm.parent_id ? Number(editForm.parent_id) : null,
        },
      });
      setNotice("Đã cập nhật đơn vị.");
      loadUnits();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function deleteUnit() {
    if (!selected) return;
    if (!window.confirm(`Xóa đơn vị "${selected.name}"?`)) return;
    setError("");
    setNotice("");
    try {
      await api(`/admin/org/${selected.id}`, { method: "DELETE" });
      setNotice(`Đã xóa "${selected.name}".`);
      setSelectedId(null);
      loadUnits();
    } catch (err) {
      setError(err.message);
    }
  }

  return (
    <div className="org-layout">
      <div className="stack">
        <section className="card">
          <h2>Cơ cấu tổ chức</h2>
          <OrgTree nodes={tree} selectedId={selectedId} onSelect={setSelectedId} allLabel="Toàn bộ cơ cấu" />
        </section>

        <form className="card stack" onSubmit={createUnit}>
          <h2>Thêm đơn vị</h2>
          <label>
            Tên đơn vị
            <input
              value={newForm.name}
              onChange={(e) => setNewForm({ ...newForm, name: e.target.value })}
              required
              maxLength={150}
            />
          </label>
          <label>
            Loại
            <select value={newForm.kind} onChange={(e) => setNewForm({ ...newForm, kind: e.target.value })}>
              <option value="dept">Phòng ban</option>
              <option value="org">Cơ quan / đơn vị cấp trên</option>
            </select>
          </label>
          <label>
            Thuộc đơn vị
            <select value={newForm.parent_id} onChange={(e) => setNewForm({ ...newForm, parent_id: e.target.value })}>
              <option value="">— Cấp cao nhất —</option>
              {options.map((o) => (
                <option key={o.id} value={o.id}>
                  {o.label}
                </option>
              ))}
            </select>
          </label>
          <div>
            <button type="submit" disabled={busy}>
              Thêm đơn vị
            </button>
          </div>
        </form>
      </div>

      <div className="stack">
        {error && <div className="error">{error}</div>}
        {notice && <div className="notice-inline">{notice}</div>}

        {selected && editForm ? (
          <form className="card stack" onSubmit={saveUnit}>
            <div className="card-head">
              <h2>{selected.name}</h2>
              <span className="badge">{selected.kind === "org" ? "Cơ quan" : "Phòng ban"}</span>
            </div>
            <div className="muted">
              Thuộc: {selected.parent_id != null ? flat.find((u) => u.id === selected.parent_id)?.name : "Cấp cao nhất"} ·
              {" "}{selected.member_count} thành viên (bao gồm đơn vị con)
            </div>
            <label>
              Tên đơn vị
              <input
                value={editForm.name}
                onChange={(e) => setEditForm({ ...editForm, name: e.target.value })}
                required
                maxLength={150}
              />
            </label>
            <label>
              Loại
              <select value={editForm.kind} onChange={(e) => setEditForm({ ...editForm, kind: e.target.value })}>
                <option value="dept">Phòng ban</option>
                <option value="org">Cơ quan / đơn vị cấp trên</option>
              </select>
            </label>
            <label>
              Thuộc đơn vị
              <select value={editForm.parent_id} onChange={(e) => setEditForm({ ...editForm, parent_id: e.target.value })}>
                <option value="">— Cấp cao nhất —</option>
                {parentChoices.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.label}
                  </option>
                ))}
              </select>
            </label>
            <div className="row">
              <button type="submit" disabled={busy}>
                Lưu đơn vị
              </button>
              <button type="button" className="danger" onClick={deleteUnit}>
                Xóa đơn vị
              </button>
            </div>
            <p className="muted">Chỉ xóa được đơn vị không còn đơn vị con và không còn thành viên.</p>
          </form>
        ) : (
          <div className="card muted">Chọn một đơn vị bên trái để xem và chỉnh sửa.</div>
        )}

        {selected && (
          <section className="card">
            <h2>Thành viên ({members.length})</h2>
            <div className="table-scroll">
              <table className="data-table">
                <thead>
                  <tr>
                    <th>Họ tên</th>
                    <th>Tài khoản</th>
                    <th>Số điện thoại</th>
                    <th>Đơn vị</th>
                    <th>Vai trò</th>
                  </tr>
                </thead>
                <tbody>
                  {members.map((m) => (
                    <tr key={m.id}>
                      <td data-label="Họ tên">{m.display_name}</td>
                      <td data-label="Tài khoản">{m.username}</td>
                      <td data-label="Số điện thoại">{m.phone || "—"}</td>
                      <td data-label="Đơn vị">{m.unit_name || "—"}</td>
                      <td data-label="Vai trò">{m.is_unit_head ? "Trưởng phòng" : "Thành viên"}</td>
                    </tr>
                  ))}
                  {members.length === 0 && (
                    <tr>
                      <td colSpan={5} className="muted">
                        Đơn vị chưa có thành viên.
                      </td>
                    </tr>
                  )}
                </tbody>
              </table>
            </div>
          </section>
        )}
      </div>
    </div>
  );
}

import { useCallback, useEffect, useMemo, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api.js";
import { useRealtime } from "../lib/realtime.js";
import OrgTree from "../components/OrgTree.jsx";

const RELATION_FILTERS = [
  { value: "all", label: "Tất cả" },
  { value: "none", label: "Chưa kết bạn" },
  { value: "outgoing", label: "Đã gửi lời mời" },
  { value: "incoming", label: "Chờ bạn chấp nhận" },
  { value: "friends", label: "Bạn bè" },
];

const RELATION_TEXT = {
  none: "",
  friends: "Bạn bè",
  outgoing: "Đã gửi lời mời",
  incoming: "Đang chờ bạn chấp nhận",
};

export default function Friends() {
  const navigate = useNavigate();
  const [data, setData] = useState({ friends: [], incoming: [], outgoing: [] });
  const [tree, setTree] = useState([]);
  const [unitId, setUnitId] = useState(null);
  const [query, setQuery] = useState("");
  const [relation, setRelation] = useState("all");
  const [members, setMembers] = useState([]);
  const [selected, setSelected] = useState([]);
  const [message, setMessage] = useState("");
  const [bulkResult, setBulkResult] = useState(null);
  const [busy, setBusy] = useState(false);

  const loadFriends = useCallback(() => {
    api("/friends").then(setData).catch((err) => setMessage(err.message));
  }, []);

  const loadTree = useCallback(() => {
    api("/org/tree").then(setTree).catch((err) => setMessage(err.message));
  }, []);

  const loadMembers = useCallback(() => {
    const params = new URLSearchParams();
    if (unitId != null) params.set("unit_id", String(unitId));
    if (query.trim()) params.set("q", query.trim());
    api(`/org/members?${params.toString()}`)
      .then((rows) => {
        setMembers(rows);
        setSelected((items) => items.filter((id) => rows.some((m) => m.id === id && m.relation === "none")));
      })
      .catch((err) => setMessage(err.message));
  }, [unitId, query]);

  useEffect(() => {
    loadFriends();
    loadTree();
  }, [loadFriends, loadTree]);

  useEffect(() => {
    const timer = setTimeout(loadMembers, 250);
    return () => clearTimeout(timer);
  }, [loadMembers]);

  const handleEvent = useCallback(
    (msg) => {
      if (msg.type === "friend_request" || msg.type === "friend_accepted") {
        loadFriends();
        loadMembers();
      }
    },
    [loadFriends, loadMembers]
  );
  useRealtime(handleEvent);

  const visibleMembers = useMemo(
    () => (relation === "all" ? members : members.filter((m) => m.relation === relation)),
    [members, relation]
  );

  const selectable = visibleMembers.filter((m) => m.relation === "none");
  const allSelectableChosen = selectable.length > 0 && selectable.every((m) => selected.includes(m.id));

  function toggleMember(id) {
    setSelected((items) => (items.includes(id) ? items.filter((x) => x !== id) : [...items, id]));
  }

  function toggleAll() {
    if (allSelectableChosen) {
      const ids = new Set(selectable.map((m) => m.id));
      setSelected((items) => items.filter((id) => !ids.has(id)));
    } else {
      const ids = new Set(selected);
      selectable.forEach((m) => ids.add(m.id));
      setSelected([...ids]);
    }
  }

  async function sendBulk() {
    if (selected.length === 0) return;
    setMessage("");
    setBulkResult(null);
    setBusy(true);
    try {
      const res = await api("/friends/requests/bulk", { method: "POST", body: { user_ids: selected } });
      setBulkResult(res);
      setSelected([]);
      loadFriends();
      loadMembers();
    } catch (err) {
      setMessage(err.message);
    } finally {
      setBusy(false);
    }
  }

  async function run(action, successText) {
    setMessage("");
    try {
      await action();
      if (successText) setMessage(successText);
      loadFriends();
      loadMembers();
    } catch (err) {
      setMessage(err.message);
    }
  }

  const sendRequest = (member) =>
    run(
      () => api("/friends/requests", { method: "POST", body: { username: member.username } }),
      "Đã gửi lời mời kết bạn"
    );
  const acceptRequest = (id) => run(() => api(`/friends/requests/${id}/accept`, { method: "POST" }));
  const removeFriendship = (id) => run(() => api(`/friends/${id}`, { method: "DELETE" }));

  async function startCall(friendId) {
    setMessage("");
    try {
      const res = await api(`/calls/${friendId}`, { method: "POST" });
      navigate(`/room/${res.code}`);
    } catch (err) {
      setMessage(err.message);
    }
  }

  const unitName = useMemo(() => {
    if (unitId == null) return "Tất cả đơn vị";
    const find = (nodes) => {
      for (const node of nodes) {
        if (node.id === unitId) return node.name;
        const inner = find(node.children || []);
        if (inner) return inner;
      }
      return null;
    };
    return find(tree) || "Đơn vị đã chọn";
  }, [tree, unitId]);

  return (
    <div className="friends">
      {message && <div className="notice">{message}</div>}

      <div className="friends-layout">
        <section className="card friends-tree">
          <h2>Đơn vị / Phòng ban</h2>
          <OrgTree nodes={tree} selectedId={unitId} onSelect={setUnitId} allLabel="Tất cả đơn vị" />
        </section>

        <section className="card friends-members">
          <h2>Thành viên · {unitName}</h2>
          <div className="toolbar">
            <input
              placeholder="Tìm theo tên, tên đăng nhập hoặc số điện thoại..."
              value={query}
              onChange={(e) => setQuery(e.target.value)}
            />
          </div>
          <div className="chips">
            {RELATION_FILTERS.map((f) => (
              <button
                key={f.value}
                type="button"
                className={relation === f.value ? "chip active" : "chip"}
                onClick={() => setRelation(f.value)}
              >
                {f.label}
              </button>
            ))}
          </div>

          <div className="toolbar bulk-bar">
            <label className="check-label">
              <input
                type="checkbox"
                checked={allSelectableChosen}
                disabled={selectable.length === 0}
                onChange={toggleAll}
              />
              Chọn tất cả chưa kết bạn ({selectable.length})
            </label>
            <span className="muted">Đã chọn: {selected.length}</span>
            <button type="button" disabled={selected.length === 0 || busy} onClick={sendBulk}>
              Gửi lời mời kết bạn
            </button>
          </div>

          {bulkResult && (
            <div className="notice">
              Đã gửi {bulkResult.sent.length} lời mời.
              {bulkResult.skipped.length > 0 && ` Bỏ qua ${bulkResult.skipped.length}.`}
              {bulkResult.skipped.length > 0 && (
                <ul className="list compact">
                  {bulkResult.skipped.map((s) => {
                    const m = members.find((x) => x.id === s.user_id);
                    return (
                      <li key={s.user_id} className="muted">
                        {m ? m.display_name : `Người dùng #${s.user_id}`}: {s.reason}
                      </li>
                    );
                  })}
                </ul>
              )}
            </div>
          )}

          <ul className="list">
            {visibleMembers.map((m) => (
              <li key={m.id} className="list-item member-item">
                <div className="member-main">
                  {m.relation === "none" ? (
                    <input
                      type="checkbox"
                      checked={selected.includes(m.id)}
                      onChange={() => toggleMember(m.id)}
                      aria-label={`Chọn ${m.display_name}`}
                    />
                  ) : (
                    <span className="checkbox-spacer" />
                  )}
                  <div>
                    <div className="strong">
                      {m.display_name}
                      {m.is_unit_head && <span className="badge">Trưởng phòng</span>}
                    </div>
                    <div className="muted">
                      @{m.username}
                      {m.unit_name && ` · ${m.unit_name}`}
                      {m.phone && ` · ${m.phone}`}
                    </div>
                  </div>
                </div>
                <div className="member-actions">
                  {m.relation === "none" && (
                    <button className="ghost" onClick={() => sendRequest(m)}>
                      Kết bạn
                    </button>
                  )}
                  {m.relation === "friends" && <span className="muted">{RELATION_TEXT.friends}</span>}
                  {m.relation === "outgoing" && <span className="muted">{RELATION_TEXT.outgoing}</span>}
                  {m.relation === "incoming" && (
                    <button onClick={() => acceptRequest(m.friendship_id)}>Chấp nhận</button>
                  )}
                </div>
              </li>
            ))}
            {visibleMembers.length === 0 && <div className="muted">Không có thành viên phù hợp.</div>}
          </ul>
        </section>
      </div>

      <section className="card">
        <h2>Lời mời đến ({data.incoming.length})</h2>
        <ul className="list">
          {data.incoming.map((f) => (
            <li key={f.id} className="list-item">
              <div className="strong">{f.requester.display_name}</div>
              <div className="row">
                <button onClick={() => acceptRequest(f.id)}>Chấp nhận</button>
                <button className="ghost" onClick={() => removeFriendship(f.id)}>Từ chối</button>
              </div>
            </li>
          ))}
          {data.incoming.length === 0 && <div className="muted">Không có lời mời nào.</div>}
        </ul>
      </section>

      <section className="card">
        <h2>Lời mời đã gửi ({data.outgoing.length})</h2>
        <ul className="list">
          {data.outgoing.map((f) => (
            <li key={f.id} className="list-item">
              <div className="strong">{f.addressee.display_name}</div>
              <button className="ghost" onClick={() => removeFriendship(f.id)}>Hủy lời mời</button>
            </li>
          ))}
          {data.outgoing.length === 0 && <div className="muted">Không có lời mời nào.</div>}
        </ul>
      </section>

      <section className="card">
        <h2>Bạn bè ({data.friends.length})</h2>
        <ul className="list">
          {data.friends.map((f) => (
            <li key={f.id} className="list-item">
              <div>
                <div className="strong">{f.display_name}</div>
                <div className="muted">@{f.username}</div>
              </div>
              <div className="row">
                <button onClick={() => startCall(f.id)}>Gọi</button>
                <button className="ghost" onClick={() => removeFriendship(f.friendship_id)}>
                  Xóa bạn
                </button>
              </div>
            </li>
          ))}
          {data.friends.length === 0 && <div className="muted">Bạn chưa có bạn bè nào.</div>}
        </ul>
      </section>
    </div>
  );
}

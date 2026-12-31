import { useCallback, useEffect, useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../lib/api.js";
import { useRealtime } from "../lib/realtime.js";

export default function Friends() {
  const navigate = useNavigate();
  const [data, setData] = useState({ friends: [], incoming: [], outgoing: [] });
  const [query, setQuery] = useState("");
  const [results, setResults] = useState([]);
  const [version, setVersion] = useState(0);
  const [message, setMessage] = useState("");

  const load = useCallback(() => {
    api("/friends").then(setData).catch((err) => setMessage(err.message));
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleEvent = useCallback(
    (msg) => {
      if (msg.type === "friend_request" || msg.type === "friend_accepted") {
        load();
        setVersion((v) => v + 1);
      }
    },
    [load]
  );
  useRealtime(handleEvent);

  useEffect(() => {
    const term = query.trim();
    if (!term) {
      setResults([]);
      return;
    }
    const timer = setTimeout(() => {
      api(`/users/search?q=${encodeURIComponent(term)}`)
        .then(setResults)
        .catch((err) => {
          setResults([]);
          setMessage(err.message);
        });
    }, 300);
    return () => clearTimeout(timer);
  }, [query, version]);

  async function run(action, successText) {
    setMessage("");
    try {
      await action();
      if (successText) setMessage(successText);
      load();
      setVersion((v) => v + 1);
    } catch (err) {
      setMessage(err.message);
    }
  }

  const sendRequest = (username) =>
    run(() => api("/friends/requests", { method: "POST", body: { username } }), "Đã gửi lời mời kết bạn");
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

  return (
    <div className="friends">
      {message && <div className="notice">{message}</div>}

      <section className="card">
        <h2>Tìm người dùng</h2>
        <input
          placeholder="Nhập tên đăng nhập..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
        />
        <ul className="list">
          {results.map((u) => (
            <li key={u.id} className="list-item">
              <div>
                <div className="strong">{u.display_name}</div>
                <div className="muted">@{u.username}</div>
              </div>
              {u.relation === "none" && <button onClick={() => sendRequest(u.username)}>Kết bạn</button>}
              {u.relation === "outgoing" && <span className="muted">Đã gửi lời mời</span>}
              {u.relation === "incoming" && (
                <button onClick={() => acceptRequest(u.friendship_id)}>Chấp nhận</button>
              )}
              {u.relation === "friends" && <span className="muted">Bạn bè</span>}
            </li>
          ))}
        </ul>
      </section>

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

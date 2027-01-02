import { useEffect } from "react";
import { getToken } from "./api.js";

const listeners = new Set();
let socket = null;
let retryTimer = null;
let pingTimer = null;
const UNAUTHORIZED = 4401;

function emit(message) {
  listeners.forEach((fn) => fn(message));
}

function open() {
  const token = getToken();
  if (!token) return;
  const protocol = window.location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${protocol}://${window.location.host}/ws`);
  socket = ws;

  ws.onopen = () => {
    ws.send(JSON.stringify({ type: "auth", token }));
    pingTimer = setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) ws.send("ping");
    }, 25000);
  };

  ws.onmessage = (event) => {
    try {
      emit(JSON.parse(event.data));
    } catch {}
  };

  ws.onclose = (event) => {
    clearInterval(pingTimer);
    socket = null;
    if (event.code === UNAUTHORIZED) return;
    if (getToken() && !retryTimer) {
      retryTimer = setTimeout(() => {
        retryTimer = null;
        open();
      }, 3000);
    }
  };
}

export function connectRealtime() {
  if (socket || retryTimer) return;
  open();
}

export function disconnectRealtime() {
  clearTimeout(retryTimer);
  retryTimer = null;
  clearInterval(pingTimer);
  if (socket) {
    const current = socket;
    socket = null;
    current.onclose = null;
    current.close();
  }
}

export function useRealtime(handler) {
  useEffect(() => {
    listeners.add(handler);
    return () => listeners.delete(handler);
  }, [handler]);
}

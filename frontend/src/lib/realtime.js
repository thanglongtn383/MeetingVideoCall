import { useEffect } from "react";
import { getToken } from "./api.js";

const listeners = new Set();
let socket = null;
let retryTimer = null;
let pingTimer = null;

function emit(message) {
  listeners.forEach((fn) => fn(message));
}

function open() {
  const token = getToken();
  if (!token) return;
  const protocol = window.location.protocol === "https:" ? "wss" : "ws";
  const ws = new WebSocket(`${protocol}://${window.location.host}/ws?token=${encodeURIComponent(token)}`);
  socket = ws;

  ws.onopen = () => {
    pingTimer = setInterval(() => {
      if (ws.readyState === WebSocket.OPEN) ws.send("ping");
    }, 25000);
  };

  ws.onmessage = (event) => {
    try {
      emit(JSON.parse(event.data));
    } catch {}
  };

  ws.onclose = () => {
    clearInterval(pingTimer);
    socket = null;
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

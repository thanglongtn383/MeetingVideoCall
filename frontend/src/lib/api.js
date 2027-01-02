const TOKEN_KEY = "meethub_token";

export function getToken() {
  return localStorage.getItem(TOKEN_KEY);
}

export function setToken(token) {
  if (token) localStorage.setItem(TOKEN_KEY, token);
  else localStorage.removeItem(TOKEN_KEY);
}

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.status = status;
  }
}

function authHeaders(extra = {}) {
  const headers = { ...extra };
  const token = getToken();
  if (token) headers.Authorization = `Bearer ${token}`;
  return headers;
}

const FLASH_KEY = "meethub_flash";

export function peekFlashMessage() {
  try {
    return sessionStorage.getItem(FLASH_KEY) || "";
  } catch {
    return "";
  }
}

export function clearFlashMessage() {
  try {
    sessionStorage.removeItem(FLASH_KEY);
  } catch {}
}

function endSession(message) {
  setToken(null);
  try {
    sessionStorage.setItem(FLASH_KEY, message);
  } catch {}
  window.location.replace("/login");
}

export async function api(path, { method = "GET", body } = {}) {
  const res = await fetch(`/api${path}`, {
    method,
    headers: authHeaders(body !== undefined ? { "Content-Type": "application/json" } : {}),
    body: body !== undefined ? JSON.stringify(body) : undefined,
  });

  if (res.status === 204) return null;

  const data = await res.json().catch(() => null);
  if (!res.ok) {
    const message = errorMessage(res.status, data);
    if (res.status === 401 && getToken() && !path.startsWith("/auth/login")) {
      endSession(message);
    }
    throw new ApiError(message, res.status);
  }
  return data;
}

export async function apiBlob(path) {
  const res = await fetch(`/api${path}`, { headers: authHeaders() });
  if (!res.ok) {
    const data = await res.json().catch(() => null);
    throw new ApiError(errorMessage(res.status, data), res.status);
  }
  return res.blob();
}

export async function apiUploadBlob(path, blob) {
  const res = await fetch(`/api${path}`, {
    method: "POST",
    headers: authHeaders({ "Content-Type": "application/octet-stream" }),
    body: blob,
  });
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new ApiError(errorMessage(res.status, data), res.status);
  }
  return data;
}

function errorMessage(status, data) {
  if (data && typeof data.detail === "string") return data.detail;
  if (data && Array.isArray(data.detail)) {
    return data.detail.map((d) => d.msg).join("; ");
  }
  if (status >= 500) return `Lỗi máy chủ (${status}). Kiểm tra log của backend.`;
  if (status === 401) return "Phiên đăng nhập đã hết hạn. Vui lòng đăng nhập lại.";
  return `Yêu cầu không hợp lệ (${status}).`;
}

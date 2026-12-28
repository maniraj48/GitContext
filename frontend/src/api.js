// Dev: Vite proxies /api to the backend. Production: set
// VITE_API_BASE_URL to the backend URL, or serve behind a proxy
// that forwards /api (see frontend/nginx.conf).
const BASE = (import.meta.env.VITE_API_BASE_URL ?? "/api").replace(/\/+$/, "");
const TOKEN_KEY = "gitcontext_token";

export const getToken = () => localStorage.getItem(TOKEN_KEY);
export const setToken = (token) =>
  token ? localStorage.setItem(TOKEN_KEY, token) : localStorage.removeItem(TOKEN_KEY);

async function request(path, options = {}) {
  const token = getToken();
  const res = await fetch(`${BASE}${path}`, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...options.headers,
    },
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    throw new Error(`${body.detail || "Request failed"} (${res.status})`);
  }
  return res.json();
}

export const createRepo = (url, force = false) =>
  request("/repos", { method: "POST", body: JSON.stringify({ url, force }) });

export const getRepoStatus = (id) => request(`/repos/${id}/status`);

export const cancelIndexing = (id) =>
  request(`/repos/${id}/cancel`, { method: "POST" });

export const syncRepo = (id) =>
  request(`/repos/${id}/sync`, { method: "POST" });

export const chat = (id, question, chatId) =>
  request(`/repos/${id}/chat`, {
    method: "POST",
    body: JSON.stringify({ question, top_k: 6, chat_id: chatId ?? null }),
    signal,
  });

export const getHistory = () => request("/history");
export const createChat = (repoId) =>
  request("/chats", { method: "POST", body: JSON.stringify({ repo_id: repoId }) });
export const getChat = (id) => request(`/chats/${id}`);
export const deleteChat = (id) => request(`/chats/${id}`, { method: "DELETE" });
export const deleteHistoryRepo = (repoId) =>
  request(`/history/repos/${repoId}`, { method: "DELETE" });

export const signup = (name, email, password) =>
  request("/auth/signup", {
    method: "POST",
    body: JSON.stringify({ name, email, password }),
  });

export const login = (email, password) =>
  request("/auth/login", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });

export const logout = () => request("/auth/logout", { method: "POST" });

export const me = () => request("/auth/me");

export const getSettings = () => request("/settings");

export const saveSettings = (settings) =>
  request("/settings", { method: "PUT", body: JSON.stringify(settings) });

export const deleteApiKey = () =>
  request("/settings/api-key", { method: "DELETE" });

// Test the typed key before saving, or the saved key when no key is given.
export const testSettings = (provider, apiKey) =>
  request("/settings/test", {
    method: "POST",
    body: JSON.stringify({ provider: provider ?? null, api_key: apiKey ?? null }),
  });

// Streaming chat: calls onEvent for each server-sent event
// ({type:"meta"|"token"|"done", ...}) as the answer arrives.
export async function chatStream(id, question, chatId, onEvent, signal) {
  const token = getToken();
  const res = await fetch(`${BASE}/repos/${id}/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
    },
    body: JSON.stringify({ question, top_k: 6, chat_id: chatId ?? null }),
    signal,
  });
  if (!res.ok || !res.body) {
    const body = await res.json().catch(() => ({}));
    throw new Error(`${body.detail || "Request failed"} (${res.status})`);
  }
  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  for (;;) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    let split;
    while ((split = buffer.indexOf("\n\n")) >= 0) {
      const raw = buffer.slice(0, split);
      buffer = buffer.slice(split + 2);
      const line = raw.split("\n").find((l) => l.startsWith("data:"));
      if (line) onEvent(JSON.parse(line.slice(5).trim()));
    }
  }
}

export const healthCheck = () => request("/health");

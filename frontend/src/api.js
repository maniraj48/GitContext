const BASE = "/api";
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
    throw new Error(body.detail || `Request failed (${res.status})`);
  }
  return res.json();
}

export const createRepo = (url) =>
  request("/repos", { method: "POST", body: JSON.stringify({ url }) });

export const getRepoStatus = (id) => request(`/repos/${id}/status`);

export const syncRepo = (id) =>
  request(`/repos/${id}/sync`, { method: "POST" });

export const chat = (id, question) =>
  request(`/repos/${id}/chat`, {
    method: "POST",
    body: JSON.stringify({ question, top_k: 6 }),
  });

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

export const testSettings = () =>
  request("/settings/test", { method: "POST" });

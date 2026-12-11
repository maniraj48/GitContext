const BASE = "/api";

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json" },
    ...options,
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

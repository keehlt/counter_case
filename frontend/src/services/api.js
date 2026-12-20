const BASE = (import.meta.env.VITE_API_URL || "http://localhost:8000").replace(/\/$/, "");

async function request(path, options = {}) {
  const res = await fetch(`${BASE}${path}`, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  if (!res.ok) {
    const body = await res.json().catch(() => ({}));
    const detail = typeof body.detail === "string"
      ? body.detail
      : Array.isArray(body.detail)
        ? body.detail.map(item => item.msg).join(" ")
        : `HTTP ${res.status}`;
    throw new Error(detail);
  }
  return res.json();
}

export const api = {
  health: () => request("/api/health"),
  samples: () => request("/api/sample-pitches"),
  start: (player_name = "Player") => request("/api/game/start", { method: "POST", body: JSON.stringify({ player_name }) }),
  pitch: (id, pitch) => request(`/api/game/${id}/pitch`, { method: "POST", body: JSON.stringify({ pitch }) }),
  reply: (id, reply) => request(`/api/game/${id}/reply`, { method: "POST", body: JSON.stringify({ reply }) }),
  evidence: (id, evidence) => request(`/api/game/${id}/evidence`, { method: "POST", body: JSON.stringify(evidence) }),
  challenge: (id, reason) => request(`/api/game/${id}/challenge`, { method: "POST", body: JSON.stringify({ reason }) }),
  bluff: (id, note = "") => request(`/api/game/${id}/bluff`, { method: "POST", body: JSON.stringify({ note }) }),
  report: id => request(`/api/game/${id}/report`),
};

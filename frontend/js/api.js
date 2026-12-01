/**
 * Central API client and HTML escaping utility.
 */

function escapeHtml(value) {
  if (value === null || value === undefined) return "";
  return String(value)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

async function apiRequest(path, options = {}) {
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

const API = {
  // Prediction
  predict: (payload) =>
    apiRequest("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  ingestSensor: (payload) =>
    apiRequest("/api/sensor/readings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),

  // Simulator
  simStatus: () => apiRequest("/api/simulator/status"),
  simStart: (body = {}) =>
    apiRequest("/api/simulator/start", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  simPause: () => apiRequest("/api/simulator/pause", { method: "POST" }),
  simResume: () => apiRequest("/api/simulator/resume", { method: "POST" }),
  simStop: () => apiRequest("/api/simulator/stop", { method: "POST" }),
  simTick: (body = {}) =>
    apiRequest("/api/simulator/tick", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  simConfigure: (body = {}) =>
    apiRequest("/api/simulator/configure", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  simProfile: (body = {}) =>
    apiRequest("/api/simulator/profile", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),

  // Machines
  listMachines: () => apiRequest("/api/machines"),
  createMachine: (body) =>
    apiRequest("/api/machines", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  updateMachine: (mid, body) =>
    apiRequest(`/api/machines/${encodeURIComponent(mid)}`, {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  machineDetail: (mid, limit = 50) =>
    apiRequest(`/api/machines/${encodeURIComponent(mid)}?limit=${limit}`),
  addMaintenance: (mid, body) =>
    apiRequest(`/api/machines/${encodeURIComponent(mid)}/maintenance`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  compareMachines: (ids) =>
    apiRequest(`/api/machines/compare?ids=${encodeURIComponent(ids.join(","))}`),

  // Analytics & Overview
  getAnalytics: () => apiRequest("/api/analytics"),

  // Alerts
  listAlerts: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return apiRequest(`/api/alerts${qs ? "?" + qs : ""}`);
  },
  ackAlert: (id) => apiRequest(`/api/alerts/${id}/acknowledge`, { method: "POST" }),
  resolveAlert: (id) => apiRequest(`/api/alerts/${id}/resolve`, { method: "POST" }),

  // History
  listHistory: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return apiRequest(`/api/history${qs ? "?" + qs : ""}`);
  },
  getHistoryItem: (id) => apiRequest(`/api/history/${id}`),

  // Models & Stats
  getModelPerformance: () => apiRequest("/api/models/performance"),
  getTrainingStats: () => apiRequest("/api/models/stats"),

  // Settings
  getSettings: () => apiRequest("/api/settings"),
  saveSettings: (body) =>
    apiRequest("/api/settings", {
      method: "PUT",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
};

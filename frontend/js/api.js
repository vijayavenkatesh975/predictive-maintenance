/**
 * API client, shared label formatter, colorblind-safe icons, and LRU response cache.
 */

function escapeHtml(val) {
  if (val === null || val === undefined) return "";
  return String(val)
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
}

function showToast(msg) {
  const root = document.getElementById("toastRoot");
  if (!root) return;
  const el = document.createElement("div");
  el.className = "toast";
  el.textContent = msg;
  root.appendChild(el);
  setTimeout(() => el.remove(), 3000);
}

/**
 * Colorblind-safe distinct icons:
 * safe = check circle | watch = warning triangle | danger = stop octagon
 */
function statusIconSvg(level) {
  if (level === "safe") {
    return `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.5" aria-hidden="true"><circle cx="12" cy="12" r="10"/><polyline points="16 9 10.5 15 8 12.5"/></svg>`;
  }
  if (level === "watch") {
    return `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`;
  }
  return `<svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><polygon points="7.86 2 16.14 2 22 7.86 22 16.14 16.14 22 7.86 22 2 16.14 2 7.86 7.86 2"/><line x1="15" y1="9" x2="9" y2="15"/><line x1="9" y1="9" x2="15" y2="15"/></svg>`;
}

function statusBadgeHtml(level) {
  const lvl = level === "danger" ? "danger" : level === "watch" ? "watch" : "safe";
  return `<span class="status-badge ${lvl}">${statusIconSvg(lvl)}<span>${lvl.toUpperCase()}</span></span>`;
}

function formatDualLabel(friendly, original) {
  return `<span class="lbl-friendly">${escapeHtml(friendly)}</span> <span class="lbl-orig">(${escapeHtml(original)})</span>`;
}

// Small LRU cache (40 items) for identical predict/sweep payloads
class LRUCache {
  constructor(max = 40) {
    this.max = max;
    this.map = new Map();
  }
  get(key) {
    if (!this.map.has(key)) return null;
    const val = this.map.get(key);
    this.map.delete(key);
    this.map.set(key, val);
    return val;
  }
  set(key, val) {
    if (this.map.has(key)) this.map.delete(key);
    else if (this.map.size >= this.max) {
      const oldest = this.map.keys().next().value;
      this.map.delete(oldest);
    }
    this.map.set(key, val);
  }
}

const predictCache = new LRUCache(40);
const sweepCache = new LRUCache(30);

async function fetchJson(path, options = {}) {
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

const API = {
  pingHealth: () => fetch("/health").then((r) => r.ok),
  getRanges: () => fetchJson("/api/ranges"),
  getLabels: () => fetchJson("/api/labels"),
  predict: async (payload, signal) => {
    const cacheKey = JSON.stringify({
      t: payload.type,
      u: payload.temp_unit,
      a: payload.air_temp,
      p: payload.process_temp,
      r: payload.rpm,
      q: payload.torque,
      w: payload.tool_wear,
    });
    const hit = predictCache.get(cacheKey);
    if (hit) return hit;

    const data = await fetchJson("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal,
    });
    predictCache.set(cacheKey, data);
    return data;
  },
  sweep: async (inputKey, payload, signal) => {
    const qs = new URLSearchParams({
      input: inputKey,
      type: payload.type,
      temp_unit: payload.temp_unit,
      air_temp: payload.air_temp,
      process_temp: payload.process_temp,
      rpm: payload.rpm,
      torque: payload.torque,
      tool_wear: payload.tool_wear,
    }).toString();
    const hit = sweepCache.get(qs);
    if (hit) return hit;
    const data = await fetchJson(`/api/sweep?${qs}`, { signal });
    sweepCache.set(qs, data);
    return data;
  },
  saveCheck: (payload) =>
    fetchJson("/api/checks", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }),
  listChecks: (params = {}) => {
    const qs = new URLSearchParams(params).toString();
    return fetchJson(`/api/checks${qs ? "?" + qs : ""}`);
  },
  getCheck: (id) => fetchJson(`/api/checks/${id}`),
  clearChecks: () => fetchJson("/api/checks", { method: "DELETE" }),
  getModelInfo: () => fetchJson("/api/model-info"),
  uploadBatch: (formData) => fetchJson("/api/batch", { method: "POST", body: formData }),
};

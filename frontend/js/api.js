/**
 * Lightweight API client and plain-language UI helpers.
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

function statusIconSvg(level) {
  if (level === "safe") {
    return `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" aria-hidden="true"><polyline points="20 6 9 17 4 12"/></svg>`;
  }
  if (level === "watch") {
    return `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>`;
  }
  return `<svg width="20" height="20" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" aria-hidden="true"><path d="M10.29 3.86L1.82 18a2 2 0 0 0 1.71 3h16.94a2 2 0 0 0 1.71-3L13.71 3.86a2 2 0 0 0-3.42 0z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>`;
}

function statusBadgeHtml(level) {
  const lvl = level === "danger" ? "danger" : level === "watch" ? "watch" : "safe";
  const label = lvl.toUpperCase();
  return `<span class="status-badge ${lvl}">${statusIconSvg(lvl)}<span>${label}</span></span>`;
}

async function fetchJson(path, options = {}) {
  const res = await fetch(path, options);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    throw new Error(data.error || `Request failed (${res.status})`);
  }
  return data;
}

const API = {
  getRanges: () => fetchJson("/api/ranges"),
  predict: (payload, signal) =>
    fetchJson("/api/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
      signal,
    }),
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

/**
 * Shared UI utilities: toasts, skeleton loaders, status chips, tooltips, count-up animation,
 * and the reusable Prediction Result Renderer (used by both Machine Prediction and History views).
 */

function showToast(message, type = "info") {
  const host = document.getElementById("toastContainer");
  if (!host) return;
  const el = document.createElement("div");
  el.className = `toast ${type}`;
  el.textContent = message;
  host.appendChild(el);
  setTimeout(() => {
    el.remove();
  }, 3800);
}

function statusChip(status) {
  const s = String(status || "UNKNOWN").toUpperCase();
  if (s === "HEALTHY" || s === "NORMAL" || s === "RESOLVED") {
    return `<span class="chip chip-ok">${escapeHtml(s)}</span>`;
  }
  if (s === "WARNING" || s === "UNUSUAL" || s === "ACKNOWLEDGED") {
    return `<span class="chip chip-warn">${escapeHtml(s)}</span>`;
  }
  if (s === "CRITICAL" || s === "OUTSIDE TRAINING DISTRIBUTION" || s === "INVALID" || s === "OPEN") {
    return `<span class="chip chip-bad">${escapeHtml(s)}</span>`;
  }
  return `<span class="chip chip-neutral">${escapeHtml(s)}</span>`;
}

function tooltipBadge(term, description) {
  return `${escapeHtml(term)} <span class="tip" tabindex="0" data-tip="${escapeHtml(description)}" aria-label="${escapeHtml(description)}">?</span>`;
}

function skeletonGrid(count = 4) {
  return `<div class="kpi-grid">${Array.from({ length: count }, () => '<div class="skeleton"></div>').join("")}</div>`;
}

function animateCountUp(el, target, suffix = "", decimals = 0) {
  if (!el) return;
  const reducedMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (reducedMotion) {
    el.textContent = Number(target).toFixed(decimals) + suffix;
    return;
  }
  const duration = 450;
  const start = performance.now();
  function frame(now) {
    const p = Math.min((now - start) / duration, 1);
    const val = target * p;
    el.textContent = val.toFixed(decimals) + suffix;
    if (p < 1) requestAnimationFrame(frame);
  }
  requestAnimationFrame(frame);
}

/**
 * Renders the full prediction analysis result inside a target container.
 * Used for both live manual prediction and inspecting saved records from Prediction History.
 */
function renderPredictionResultView(container, data) {
  if (!container || !data) return;

  const pct = data.failure_probability_pct != null
    ? data.failure_probability_pct
    : Math.round((data.calibrated_probability || 0) * 10000) / 100;
  const rawPct = ((data.raw_score || 0) * 100).toFixed(1);
  const status = data.health_status || "HEALTHY";
  const colorVar = status === "CRITICAL" ? "var(--bad)" : status === "WARNING" ? "var(--warn)" : "var(--ok)";

  const dq = data.data_quality || {};
  const dqStatus = dq.status || "Normal";
  const dqBannerClass =
    dqStatus === "Outside Training Distribution"
      ? "banner-bad"
      : dqStatus === "Unusual"
      ? "banner-warn"
      : "banner-ok";

  const expl = data.explanation || {};
  const topFeats = expl.top_features || [];
  const maxAbsShap = Math.max(...topFeats.map((x) => Math.abs(x.contribution || 0)), 0.01);

  const recs = data.recommendations || {};
  const actions = recs.actions || [];
  const heuristics = recs.heuristic_findings || [];

  const modes = data.failure_modes || {};
  const reliableModes = Object.entries(modes).filter(([, m]) => m.reliable);
  const unreliableModes = Object.entries(modes).filter(([, m]) => !m.reliable);

  container.innerHTML = `
    <div class="card" style="margin-bottom:1.15rem">
      <div class="card-header">
        <div>
          <h3 class="card-title">Prediction Result — ${escapeHtml(data.machine_id)}</h3>
          <span class="muted small">
            Timestamp: ${escapeHtml(data.timestamp || "")} · Model: ${escapeHtml(data.model_info?.selected_model || "")} v${escapeHtml(data.model_info?.model_version || "")}
          </span>
        </div>
        ${statusChip(status)}
      </div>

      <div class="prob-hero">
        <div class="gauge-box">
          <svg viewBox="0 0 220 130" style="width:100%;height:auto" role="img" aria-label="Failure probability gauge">
            <path d="M20 115 A90 90 0 0 1 200 115" class="gauge-track" pathLength="100"></path>
            <path d="M20 115 A90 90 0 0 1 200 115" class="gauge-fill" pathLength="100"
              stroke="${colorVar}" stroke-dasharray="100" stroke-dashoffset="${Math.max(0, 100 - pct)}"></path>
            <text x="110" y="98" text-anchor="middle" style="font-size:30px;font-weight:700;fill:var(--ink)">${pct.toFixed(1)}%</text>
          </svg>
          <div class="small muted">Calibrated Failure Probability</div>
        </div>

        <div style="flex:1;min-width:250px">
          <div style="font-size:1.1rem;font-weight:700;margin-bottom:0.25rem">
            Predicted Result: ${escapeHtml(data.predicted_result)}
          </div>
          <div class="prob-bar-wrap">
            <div class="prob-bar-fill" style="width:${Math.min(100, pct)}%;background:${colorVar}"></div>
          </div>
          <p class="small" style="margin:0.4rem 0">
            <strong>Primary ${tooltipBadge("Calibrated Probability", "SMOTE shifts class balance during training. Calibration rescales raw model output back toward the true ~3.3% failure rate.")}:</strong>
            ${pct.toFixed(2)}% &nbsp;|&nbsp;
            <strong>Raw Pipeline Score:</strong> ${rawPct}%
          </p>
          <p class="small muted" style="margin:0.35rem 0">
            ${escapeHtml(data.calibration_note || "Estimated probability of the failure label learned from the synthetic AI4I 2020 dataset, not a guaranteed future breakdown.")}
          </p>
          <div class="btn-row" style="margin-top:0.65rem">
            <a href="#/history" class="btn btn-secondary btn-sm">View in Prediction History</a>
          </div>
        </div>
      </div>
    </div>

    <div class="banner ${dqBannerClass}">
      <div style="display:flex;justify-content:space-between;align-items:center;gap:0.5rem;flex-wrap:wrap">
        <strong>Data Quality Check (Separate from Machine Health):</strong>
        ${statusChip(dqStatus)}
      </div>
      ${
        dq.warnings && dq.warnings.length
          ? `<ul style="margin:0.45rem 0 0;padding-left:1.2rem">${dq.warnings.map((w) => `<li>${escapeHtml(w)}</li>`).join("")}</ul>`
          : `<p style="margin:0.35rem 0 0">All six sensor inputs fall within normal training-set quantiles.</p>`
      }
    </div>

    <div class="card" style="margin-bottom:1.15rem">
      <div class="card-header">
        <h3 class="card-title">Sensor Reading Analysis vs. AI4I 2020 Training Reference</h3>
      </div>
      <div class="table-wrap">
        <table>
          <thead>
            <tr>
              <th>Sensor</th>
              <th>Reading</th>
              <th>Unit</th>
              <th>Dataset Range (Min–Max)</th>
              <th>Status</th>
              <th>Explanation</th>
            </tr>
          </thead>
          <tbody>
            ${(dq.sensor_analysis || [])
              .map(
                (s) => `
              <tr>
                <td><strong>${escapeHtml(s.sensor)}</strong></td>
                <td>${escapeHtml(s.value)}</td>
                <td>${escapeHtml(s.unit)}</td>
                <td>${escapeHtml(s.dataset_range)}</td>
                <td>${statusChip(s.range_status)}</td>
                <td class="small">${escapeHtml(s.explanation)}</td>
              </tr>`
              )
              .join("")}
          </tbody>
        </table>
      </div>
    </div>

    <div class="grid-2" style="margin-bottom:1.15rem">
      <div class="card">
        <div class="card-header">
          <h3 class="card-title">${tooltipBadge("SHAP Feature Contributions", "SHapley Additive exPlanations quantify how much each sensor pushed this exact prediction toward or away from failure.")}</h3>
          <span class="chip chip-info">${escapeHtml(expl.explained_by_model || "TreeExplainer")}</span>
        </div>
        <p class="small muted" style="margin-top:0">${escapeHtml(expl.note || "")}</p>
        ${topFeats
          .map((f) => {
            const wPct = Math.max(4, Math.round((Math.abs(f.contribution) / maxAbsShap) * 100));
            const isPos = f.contribution >= 0;
            return `
            <div class="shap-row">
              <div><strong>${escapeHtml(f.feature)}</strong></div>
              <div class="shap-track"><div class="${isPos ? "shap-fill-pos" : "shap-fill-neg"}" style="width:${wPct}%"></div></div>
              <div style="text-align:right;font-variant-numeric:tabular-nums">${f.contribution >= 0 ? "+" : ""}${f.contribution.toFixed(3)}</div>
            </div>`;
          })
          .join("")}
        <ul class="small" style="padding-left:1.15rem;margin-top:0.8rem">
          ${topFeats.slice(0, 4).map((f) => `<li>${escapeHtml(f.sentence)}</li>`).join("")}
        </ul>
      </div>

      <div class="card">
        <div class="card-header">
          <h3 class="card-title">Maintenance Recommendations</h3>
        </div>
        <p style="margin-top:0">${escapeHtml(recs.summary || "")}</p>
        <ul style="padding-left:1.2rem">
          ${actions.map((a) => `<li>${escapeHtml(a)}</li>`).join("")}
        </ul>
        ${
          heuristics.length
            ? `<div class="banner banner-warn" style="margin-top:0.75rem;margin-bottom:0">
                <strong>AI4I Documentation Heuristics (Not ML Output):</strong>
                <ul class="small" style="margin:0.35rem 0 0;padding-left:1.15rem">
                  ${heuristics.map((h) => `<li><strong>${escapeHtml(h.rule)}:</strong> ${escapeHtml(h.detail)}</li>`).join("")}
                </ul>
              </div>`
            : `<p class="small muted">${escapeHtml(recs.heuristic_disclaimer || "")}</p>`
        }
      </div>
    </div>

    <div class="card">
      <div class="card-header">
        <h3 class="card-title">Individual Failure Mode Estimates (Reliable Modes Only)</h3>
      </div>
      ${
        reliableModes.length
          ? `<div class="kpi-grid">
              ${reliableModes
                .map(
                  ([code, m]) => `
                <div class="kpi-card">
                  <div class="kpi-label">${escapeHtml(code)} — ${escapeHtml(m.name)}</div>
                  <div class="kpi-num">${(m.probability * 100).toFixed(1)}%</div>
                  <div class="kpi-sub">Test Recall: ${m.recall} · PR-AUC: ${m.pr_auc}</div>
                </div>`
                )
                .join("")}
            </div>`
          : `<p class="muted">No per-mode models met reliability criteria.</p>`
      }
      ${
        unreliableModes.length
          ? `<p class="small muted" style="margin-bottom:0">
              <strong>Withheld Modes (Insufficient Test Reliability):</strong>
              ${unreliableModes.map(([code, m]) => `${escapeHtml(code)} (${escapeHtml(m.reason || "unreliable")})`).join(" | ")}
            </p>`
          : ""
      }
    </div>
  `;
}

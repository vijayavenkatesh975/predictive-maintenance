/**
 * Page 1: "Check a Machine"
 * Real-time debounced (120ms + immediate on release) hybrid prediction with:
 * - Optimistic client-side rule engine (from shared rule_config JSON)
 * - Hysteresis (~3 points) to prevent boundary flicker
 * - AbortController + monotonic request counter
 * - GPU-only animations (transform/opacity) & requestAnimationFrame count-up
 * - 8 plain SVG+CSS visuals: Speedometer gauge, Health zone sliders, 5 Cause meters,
 *   3-part interactive Machine SVG, What-If fix cards, Risk Curve, Summary, Mobile sticky bar.
 */

window.Pages = window.Pages || {};

function clamp01(v) {
  return Math.max(0, Math.min(1, v));
}

function applyHysteresis(riskPct, prevLevel, cfg) {
  const safeMax = cfg.safe_max ?? 25;
  const watchMax = cfg.watch_max ?? 60;
  const h = 3; // 3-point hysteresis band

  if (!prevLevel) {
    return riskPct <= safeMax ? "safe" : riskPct <= watchMax ? "watch" : "danger";
  }
  if (prevLevel === "safe") {
    if (riskPct > watchMax + h) return "danger";
    if (riskPct > safeMax + h) return "watch";
    return "safe";
  }
  if (prevLevel === "watch") {
    if (riskPct <= safeMax - h) return "safe";
    if (riskPct > watchMax + h) return "danger";
    return "watch";
  }
  // prevLevel === "danger"
  if (riskPct <= safeMax - h) return "safe";
  if (riskPct <= watchMax - h) return "watch";
  return "danger";
}

function optimisticCompute(inp, cfg, labels) {
  const air = inp.temp_unit === "C" ? parseFloat(inp.air_temp) + 273.15 : parseFloat(inp.air_temp);
  const proc = inp.temp_unit === "C" ? parseFloat(inp.process_temp) + 273.15 : parseFloat(inp.process_temp);
  const rpm = parseFloat(inp.rpm);
  const torque = parseFloat(inp.torque);
  const wear = parseFloat(inp.tool_wear);
  const mtype = inp.type || "M";

  const hdf = cfg.hdf;
  const tempDiff = proc - air;
  const tempRamp = clamp01((hdf.temp_diff_start - tempDiff) / (hdf.temp_diff_start - hdf.temp_diff_full)) * 100;
  const rpmWeight = hdf.rpm_min_factor + (1 - hdf.rpm_min_factor) * clamp01((hdf.rpm_high_base - rpm) / (hdf.rpm_high_base - hdf.rpm_low_full));
  const highProc = clamp01((proc - hdf.high_proc_start) / (hdf.high_proc_full - hdf.high_proc_start)) * 75;
  const hdfScore = Math.max(tempRamp * rpmWeight, highProc);

  const pwf = cfg.pwf;
  const powerW = torque * rpm * 2 * Math.PI / 60;
  const lowPwf = clamp01((pwf.low_start - powerW) / (pwf.low_start - pwf.low_full)) * 100;
  const highPwf = clamp01((powerW - pwf.high_start) / (pwf.high_full - pwf.high_start)) * 100;
  const pwfScore = Math.max(lowPwf, highPwf);

  const osf = cfg.osf;
  const limit = osf.limits[mtype] || 12000;
  const strain = wear * torque;
  const osfScore = clamp01((strain - osf.start_ratio * limit) / ((osf.full_ratio - osf.start_ratio) * limit)) * 100;

  const twf = cfg.twf;
  const twfScore = clamp01((wear - twf.wear_start) / (twf.wear_full - twf.wear_start)) * 100;
  const rnfScore = cfg.rnf.baseline;

  const scores = { TWF: twfScore, HDF: hdfScore, PWF: pwfScore, OSF: osfScore, RNF: rnfScore };
  let survive = 1;
  Object.values(scores).forEach((s) => {
    survive *= 1 - clamp01(s / 100);
  });
  const risk = Math.round((1 - survive) * 100);

  const perCause = Object.entries(scores)
    .map(([code, sc]) => {
      const m = labels.causes[code];
      const sInt = Math.round(sc);
      const lvl = sInt <= cfg.safe_max ? "safe" : sInt <= cfg.watch_max ? "watch" : "danger";
      return {
        code,
        plain_name: m.friendly,
        original_name: m.original,
        full_name: m.full,
        score: sInt,
        level: lvl,
        action: m.action,
        part: m.part,
      };
    })
    .sort((a, b) => b.score - a.score);

  const cScore = Math.round(hdfScore);
  const mScore = Math.round(Math.max(pwfScore, osfScore));
  const tScore = Math.round(twfScore);
  const toLvl = (s) => (s <= cfg.safe_max ? "safe" : s <= cfg.watch_max ? "watch" : "danger");

  return {
    risk_percent: risk,
    per_cause: perCause,
    machine_parts: {
      cooling: { score: cScore, level: toLvl(cScore), explanation: cScore > 25 ? "Temperature gap is narrowing." : "Cooling looks normal." },
      motor: { score: mScore, level: toLvl(mScore), explanation: mScore > 25 ? "Power or work load is near limits." : "Motor power and load look safe." },
      tool: { score: tScore, level: toLvl(tScore), explanation: tScore > 25 ? "Tool wear is elevated." : "Tool has plenty of life." },
    },
  };
}

function buildZoneGradientCss(f, unit) {
  const min = parseFloat(f.slider_min);
  const max = parseFloat(f.slider_max);
  const span = Math.max(max - min, 1);
  const pct = (v) => Math.max(0, Math.min(100, ((v - min) / span) * 100)).toFixed(1);

  const sLo = unit === "C" && (f.key === "air_temp" || f.key === "process_temp") ? f.safe_min - 273.15 : f.safe_min;
  const sHi = unit === "C" && (f.key === "air_temp" || f.key === "process_temp") ? f.safe_max - 273.15 : f.safe_max;
  const dLo = unit === "C" && (f.key === "air_temp" || f.key === "process_temp") ? f.danger_low - 273.15 : f.danger_low;
  const dHi = unit === "C" && (f.key === "air_temp" || f.key === "process_temp") ? f.danger_high - 273.15 : f.danger_high;

  if (f.key === "tool_wear") {
    return `linear-gradient(90deg, var(--safe) 0% ${pct(sHi)}%, var(--watch) ${pct(sHi)}% ${pct(dHi)}%, var(--danger) ${pct(dHi)}% 100%)`;
  }
  return `linear-gradient(90deg, var(--danger) 0% ${pct(dLo)}%, var(--watch) ${pct(dLo)}% ${pct(sLo)}%, var(--safe) ${pct(sLo)}% ${pct(sHi)}%, var(--watch) ${pct(sHi)}% ${pct(dHi)}%, var(--danger) ${pct(dHi)}% 100%)`;
}

function renderRiskCurveSvg(container, sweepData, cfg) {
  if (!container || !sweepData || !sweepData.points?.length) return;
  const w = 360;
  const h = 140;
  const padL = 32;
  const padR = 12;
  const padT = 10;
  const padB = 24;
  const plotW = w - padL - padR;
  const plotH = h - padT - padB;

  const pts = sweepData.points;
  const minX = sweepData.slider_min;
  const maxX = sweepData.slider_max;
  const xToPx = (x) => padL + ((x - minX) / Math.max(maxX - minX, 1)) * plotW;
  const yToPx = (y) => padT + (1 - y / 100) * plotH;

  const ySafeTop = yToPx(cfg.safe_max);
  const yWatchTop = yToPx(cfg.watch_max);
  const pathD = pts
    .map((p, idx) => `${idx === 0 ? "M" : "L"}${xToPx(p.x).toFixed(1)},${yToPx(p.risk).toFixed(1)}`)
    .join(" ");

  const curPx = xToPx(Math.min(Math.max(sweepData.current_x, minX), maxX));
  const curPy = yToPx(sweepData.current_y);

  container.innerHTML = `
    <div class="helper-text" style="margin-bottom:0.3rem">
      What happens if I change ${formatDualLabel(sweepData.friendly, sweepData.original)}?
    </div>
    <svg viewBox="0 0 ${w} ${h}" style="width:100%;height:auto;display:block" role="img" aria-label="Risk curve chart">
      <rect x="${padL}" y="${padT}" width="${plotW}" height="${(yWatchTop - padT).toFixed(1)}" fill="var(--danger-bg)" opacity="0.65"/>
      <rect x="${padL}" y="${yWatchTop.toFixed(1)}" width="${plotW}" height="${(ySafeTop - yWatchTop).toFixed(1)}" fill="var(--watch-bg)" opacity="0.65"/>
      <rect x="${padL}" y="${ySafeTop.toFixed(1)}" width="${plotW}" height="${(padT + plotH - ySafeTop).toFixed(1)}" fill="var(--safe-bg)" opacity="0.65"/>
      <text x="4" y="${padT + 10}" font-size="10" fill="var(--muted)">100%</text>
      <text x="8" y="${padT + plotH}" font-size="10" fill="var(--muted)">0%</text>
      <text x="${padL}" y="${h - 5}" font-size="10" fill="var(--muted)">${minX}</text>
      <text x="${w - padR - 24}" y="${h - 5}" font-size="10" fill="var(--muted)">${maxX}</text>
      <path d="${pathD}" fill="none" stroke="var(--primary)" stroke-width="2.6" stroke-linejoin="round"/>
      <circle cx="${curPx.toFixed(1)}" cy="${curPy.toFixed(1)}" r="5.5" fill="var(--ink)" stroke="var(--card)" stroke-width="2"/>
    </svg>
  `;
}

function renderFullResultCard(res, options = {}) {
  const { showSaveButton = true, onSave = null, container = null } = options;
  if (!container || !res) return;

  const lvl = res.level || "safe";
  const pct = res.risk_percent ?? 0;
  const causes = res.per_cause || [];
  const topConcern = res.biggest_concern || causes[0];
  const parts = res.machine_parts || {};
  const whatIf = res.what_if || [];
  const factors = res.top_factors || [];
  const deg = -90 + (pct / 100) * 180;

  container.innerHTML = `
    <div class="hero-status-wrap ${lvl}">
      <div class="hero-top-row">
        <div class="traffic-icon">${statusIconSvg(lvl)}</div>
        <div>
          <div class="traffic-label">${escapeHtml(res.status_label || lvl.toUpperCase())}</div>
          <div><strong>${escapeHtml(res.headline || "")}</strong></div>
        </div>
      </div>
      <p class="summary-sentence">${escapeHtml(res.summary_sentence || "")}</p>
    </div>

    <div class="speedo-box">
      <svg viewBox="0 0 240 132" style="width:100%;height:auto" role="img" aria-label="Risk gauge showing ${pct}%">
        <!-- 3 colored semicircle zones: 0-25% green, 25-60% yellow, 60-100% red -->
        <path d="M 25 115 A 95 95 0 0 1 215 115" fill="none" stroke="var(--line)" stroke-width="18"/>
        <path d="M 25 115 A 95 95 0 0 1 215 115" fill="none" stroke="var(--safe)" stroke-width="16" pathLength="100" stroke-dasharray="25 100"/>
        <path d="M 25 115 A 95 95 0 0 1 215 115" fill="none" stroke="var(--watch)" stroke-width="16" pathLength="100" stroke-dasharray="35 100" stroke-dashoffset="-25"/>
        <path d="M 25 115 A 95 95 0 0 1 215 115" fill="none" stroke="var(--danger)" stroke-width="16" pathLength="100" stroke-dasharray="40 100" stroke-dashoffset="-60"/>
        <g id="gaugeNeedleGroup" class="needle-group" style="transform:rotate(${deg.toFixed(1)}deg)">
          <line x1="120" y1="115" x2="120" y2="32" stroke="var(--ink)" stroke-width="4" stroke-linecap="round"/>
          <circle cx="120" cy="115" r="7" fill="var(--ink)"/>
        </g>
      </svg>
      <div class="big-pct"><span id="riskCountNum">${pct}</span>% chance of trouble</div>
    </div>

    <!-- 5 Failure Cause Meters -->
    <div class="result-section">
      <h3>What is likely wrong</h3>
      ${
        topConcern && topConcern.score >= 15
          ? `<div class="helper-text" style="margin-bottom:0.45rem;font-weight:700;color:var(--ink)">Biggest concern: ${formatDualLabel(topConcern.plain_name, topConcern.original_name)}</div>`
          : ""
      }
      <div id="causeMetersHost">
        ${causes
          .map(
            (c, idx) => `
          <div class="cause-row ${idx === 0 && c.score >= 15 ? "top-concern" : ""}">
            <div class="cause-head">
              <span>${formatDualLabel(c.plain_name, c.original_name)}</span>
              <strong>${c.score}%</strong>
            </div>
            <div class="meter-track">
              <div class="meter-fill ${c.level}" style="transform:scaleX(${(c.score / 100).toFixed(3)})"></div>
            </div>
          </div>`
          )
          .join("")}
      </div>
    </div>

    <!-- Interactive 3-Part SVG Machine Diagram -->
    <div class="result-section">
      <h3>Machine parts check (tap or hover a part)</h3>
      <div class="machine-svg-wrap">
        <svg viewBox="0 0 340 120" style="width:100%;max-width:340px;height:auto" role="img" aria-label="Interactive machine parts diagram">
          <!-- Cooling Fan / Heat Block -->
          <g class="machine-part" data-part="cooling" tabindex="0" role="button" aria-label="Cooling and heat part">
            <rect x="14" y="20" width="90" height="72" rx="10" stroke-width="2.5" class="part-${parts.cooling?.level || "safe"}"/>
            <circle cx="59" cy="48" r="16" fill="none" stroke="currentColor" stroke-width="2"/>
            <text x="59" y="80" text-anchor="middle" font-size="11" font-weight="700" fill="var(--ink)">Cooling (${parts.cooling?.score ?? 0}%)</text>
          </g>
          <!-- Motor / Power & Load -->
          <g class="machine-part" data-part="motor" tabindex="0" role="button" aria-label="Motor and power part">
            <rect x="122" y="14" width="106" height="84" rx="10" stroke-width="2.5" class="part-${parts.motor?.level || "safe"}"/>
            <path d="M178 30 L166 50 L177 50 L172 68 L187 46 L176 46 Z" fill="var(--ink)"/>
            <text x="175" y="86" text-anchor="middle" font-size="11" font-weight="700" fill="var(--ink)">Motor/Load (${parts.motor?.score ?? 0}%)</text>
          </g>
          <!-- Cutting Tool -->
          <g class="machine-part" data-part="tool" tabindex="0" role="button" aria-label="Cutting tool part">
            <polygon points="246,32 322,32 322,74 268,74 246,53" stroke-width="2.5" class="part-${parts.tool?.level || "safe"}"/>
            <text x="284" y="96" text-anchor="middle" font-size="11" font-weight="700" fill="var(--ink)">Tool (${parts.tool?.score ?? 0}%)</text>
          </g>
        </svg>
        <div id="partExplainText" class="helper-text" style="margin-top:0.35rem;font-weight:600;color:var(--ink)">
          Tap any part above to see its status.
        </div>
      </div>
    </div>

    <!-- What-If Cards -->
    ${
      whatIf.length
        ? `<div class="result-section">
            <h3>Fastest ways to lower risk</h3>
            ${whatIf
              .map(
                (w) => `
              <div class="whatif-card">
                <div><strong>${escapeHtml(w.message)}</strong></div>
                <div class="whatif-bars">
                  <div>Now (${w.current_risk}%) <div class="meter-track"><div class="meter-fill danger" style="transform:scaleX(${(w.current_risk / 100).toFixed(2)})"></div></div></div>
                  <div>After (${w.new_risk}%) <div class="meter-track"><div class="meter-fill safe" style="transform:scaleX(${(w.new_risk / 100).toFixed(2)})"></div></div></div>
                </div>
                <button type="button" class="btn btn-secondary btn-sm btn-apply-whatif" data-key="${escapeHtml(w.input_key)}" data-val="${w.to_value}">Apply this</button>
              </div>`
              )
              .join("")}
          </div>`
        : ""
    }

    <!-- Why this result + What to do -->
    <div class="result-section">
      <h3>Why this result</h3>
      <ul class="result-list">
        ${factors.map((f) => `<li>${escapeHtml(f.message)}</li>`).join("")}
      </ul>
    </div>

    <!-- Risk Curve placeholder -->
    <div class="result-section" id="riskCurveHost"></div>

    ${
      showSaveButton
        ? `<div class="result-section">
            <button id="btnSaveCheck" class="btn btn-primary" type="button">Save this check</button>
          </div>`
        : ""
    }

    <p class="disclaimer-note">${escapeHtml(res.disclaimer || "This is an estimate based on sample data, not a guarantee.")}</p>
  `;

  // Wire tap & hover explanations for machine SVG parts
  const partExplain = container.querySelector("#partExplainText");
  container.querySelectorAll(".machine-part").forEach((el) => {
    const showPart = () => {
      const pKey = el.dataset.part;
      const pData = parts[pKey];
      if (partExplain && pData) {
        partExplain.textContent = pData.explanation;
      }
    };
    el.addEventListener("click", showPart);
    el.addEventListener("mouseenter", showPart);
    el.addEventListener("keydown", (e) => {
      if (e.key === "Enter" || e.key === " ") {
        e.preventDefault();
        showPart();
      }
    });
  });

  if (showSaveButton && onSave) {
    container.querySelector("#btnSaveCheck")?.addEventListener("click", onSave);
  }
}

window.Pages.check = {
  async render(root) {
    root.innerHTML = `
      <div id="warmPillBar" class="status-pill-bar"></div>
      <div class="card"><p>Loading machine check tool...</p></div>
    `;

    let warmTimer = setTimeout(() => {
      const bar = document.getElementById("warmPillBar");
      if (bar) bar.innerHTML = `<span class="info-pill">Warming up, one moment...</span>`;
    }, 800);

    let rangesData;
    try {
      rangesData = await API.getRanges();
    } catch (err) {
      clearTimeout(warmTimer);
      root.innerHTML = `<div class="card"><p class="inline-error">${escapeHtml(err.message)}</p></div>`;
      return;
    }
    clearTimeout(warmTimer);

    const fields = rangesData.fields || [];
    const examples = rangesData.examples || {};
    const labels = rangesData.labels || {};
    const ruleConfig = rangesData.rule_config || {};
    const defaults = examples.healthy;

    root.innerHTML = `
      <div id="statusPillBar" class="status-pill-bar"></div>
      <h1>Check a Machine</h1>
      <p class="lead">Move any slider to see instantly how safe the machine is and what needs attention.</p>

      <div class="check-layout">
        <section class="card" aria-label="Machine inputs">
          <div class="btn-row" style="margin-bottom:1rem">
            <span style="font-weight:700">Try an example:</span>
            <button type="button" class="btn btn-secondary btn-sm" id="exHealthy">Healthy machine</button>
            <button type="button" class="btn btn-secondary btn-sm" id="exOverheat">Overheating machine</button>
            <button type="button" class="btn btn-secondary btn-sm" id="exWorn">Worn-out tool</button>
            <button type="button" class="btn btn-secondary btn-sm" id="btnReset">Reset</button>
          </div>

          <div class="input-block">
            <div class="input-top">
              <label for="inp_name"><span class="lbl-friendly">Machine name (optional)</span></label>
            </div>
            <input id="inp_name" type="text" placeholder="e.g. Line A Cutter">
            <div class="helper-text">Give this check a name if you want to save it in History.</div>
          </div>

          <div class="input-block">
            <div class="input-top">
              <label id="typeLabel">${formatDualLabel(labels.inputs.type.friendly, labels.inputs.type.original)}</label>
            </div>
            <div class="type-pills" role="group" aria-labelledby="typeLabel">
              <button type="button" class="type-pill" data-type="L">Light (L)</button>
              <button type="button" class="type-pill active" data-type="M">Medium (M)</button>
              <button type="button" class="type-pill" data-type="H">Heavy (H)</button>
            </div>
            <div class="helper-text">${escapeHtml(labels.inputs.type.helper)}</div>
          </div>

          <div class="input-block">
            <div class="input-top">
              <label for="inp_unit"><span class="lbl-friendly">Temperature unit</span></label>
            </div>
            <select id="inp_unit" aria-label="Temperature unit">
              <option value="K" selected>Kelvin (K)</option>
              <option value="C">Celsius (°C)</option>
            </select>
          </div>

          <div id="slidersHost">
            ${fields
              .map(
                (f) => `
              <div class="input-block" data-key="${escapeHtml(f.key)}">
                <div class="input-top">
                  <label for="num_${escapeHtml(f.key)}">${formatDualLabel(f.friendly, f.original)}</label>
                </div>
                <div class="slider-row">
                  <div class="range-wrap">
                    <input id="rng_${escapeHtml(f.key)}" class="zone-slider" type="range"
                      min="${f.slider_min}" max="${f.slider_max}" step="${f.step}" value="${defaults[f.key]}"
                      style="background:${buildZoneGradientCss(f, "K")}"
                      aria-label="${escapeHtml(f.friendly)} slider">
                  </div>
                  <input id="num_${escapeHtml(f.key)}" type="number" step="${f.step}" value="${defaults[f.key]}" aria-label="${escapeHtml(f.friendly)} number">
                </div>
                <div class="health-bar-meta">
                  <span id="help_${escapeHtml(f.key)}">${escapeHtml(f.helper)}</span>
                  <span id="badge_${escapeHtml(f.key)}">${statusBadgeHtml("safe")}</span>
                </div>
                <div class="inline-error" id="err_${escapeHtml(f.key)}" role="alert"></div>
              </div>`
              )
              .join("")}
          </div>
        </section>

        <section id="resultCard" class="card result-card" aria-live="polite" aria-label="Machine health result">
          <div id="resultBody"><p>Checking machine...</p></div>
        </section>
      </div>

      <div id="mobileStickyResult" class="mobile-sticky-bar" role="button" tabindex="0" aria-label="Tap to view full machine check result">
        <div id="stickyBadgeHost">${statusBadgeHtml("safe")}</div>
        <div><strong id="stickyPct">0%</strong> <span id="stickySummary" class="helper-text" style="margin:0">Tap for details</span></div>
      </div>
    `;

    let selectedType = defaults.type || "M";
    let tempUnit = "K";
    let lastTouchedKey = "tool_wear";
    let currentLevel = null;
    let displayedRisk = 0;
    let debounceTimer = null;
    let activePredictCtrl = null;
    let activeSweepCtrl = null;
    let reqCounter = 0;
    let lastGoodResult = null;

    const pillBar = document.getElementById("statusPillBar");
    const resultCard = document.getElementById("resultCard");
    const resultBody = document.getElementById("resultBody");
    const unitSel = document.getElementById("inp_unit");

    const reducedMotion = () =>
      window.matchMedia("(prefers-reduced-motion: reduce)").matches ||
      document.body.classList.contains("low-end");

    function animateRiskCount(targetPct) {
      const numEl = document.getElementById("riskCountNum");
      const stickyPct = document.getElementById("stickyPct");
      if (!numEl) return;
      if (reducedMotion()) {
        displayedRisk = targetPct;
        numEl.textContent = String(targetPct);
        if (stickyPct) stickyPct.textContent = `${targetPct}%`;
        return;
      }
      const startVal = displayedRisk;
      const startTime = performance.now();
      const duration = 340;
      function step(now) {
        const p = Math.min((now - startTime) / duration, 1);
        const eased = 1 - Math.pow(1 - p, 3);
        const val = Math.round(startVal + (targetPct - startVal) * eased);
        numEl.textContent = String(val);
        if (stickyPct) stickyPct.textContent = `${val}%`;
        if (p < 1) {
          requestAnimationFrame(step);
        } else {
          displayedRisk = targetPct;
        }
      }
      requestAnimationFrame(step);
    }

    function updateInputHealthBadges(distList) {
      if (!distList) return;
      distList.forEach((d) => {
        const el = document.getElementById(`badge_${d.key}`);
        if (el) el.innerHTML = statusBadgeHtml(d.status);
      });
    }

    function updateStickyMobileBar(res) {
      const sb = document.getElementById("stickyBadgeHost");
      const sp = document.getElementById("stickyPct");
      const ss = document.getElementById("stickySummary");
      if (sb) sb.innerHTML = statusBadgeHtml(res.level);
      if (sp) sp.textContent = `${res.risk_percent}%`;
      if (ss) ss.textContent = res.headline || "Tap for details";
    }

    function setType(t) {
      selectedType = t;
      root.querySelectorAll(".type-pill").forEach((b) => {
        b.classList.toggle("active", b.dataset.type === t);
      });
    }

    function updateUnitLabelsAndValues(nextUnit) {
      if (nextUnit === tempUnit) return;
      ["air_temp", "process_temp"].forEach((k) => {
        const rng = document.getElementById(`rng_${k}`);
        const num = document.getElementById(`num_${k}`);
        const help = document.getElementById(`help_${k}`);
        const field = fields.find((f) => f.key === k);
        const cur = parseFloat(num.value);
        if (nextUnit === "C") {
          rng.min = (field.slider_min - 273.15).toFixed(0);
          rng.max = (field.slider_max - 273.15).toFixed(0);
          if (!Number.isNaN(cur)) {
            const cVal = (cur - 273.15).toFixed(1);
            num.value = cVal;
            rng.value = cVal;
          }
          rng.style.background = buildZoneGradientCss(field, "C");
          if (help) help.textContent = `Normal: ${Math.round(field.min - 273.15)} to ${Math.round(field.max - 273.15)} °C`;
        } else {
          rng.min = field.slider_min;
          rng.max = field.slider_max;
          if (!Number.isNaN(cur)) {
            const kVal = (cur + 273.15).toFixed(1);
            num.value = kVal;
            rng.value = kVal;
          }
          rng.style.background = buildZoneGradientCss(field, "K");
          if (help) help.textContent = field.helper;
        }
      });
      tempUnit = nextUnit;
    }

    function validateInputs() {
      let ok = true;
      fields.forEach((f) => {
        const numEl = document.getElementById(`num_${f.key}`);
        const errEl = document.getElementById(`err_${f.key}`);
        errEl.textContent = "";
        const v = parseFloat(numEl.value);
        if (Number.isNaN(v)) {
          errEl.textContent = "Please enter a valid number.";
          ok = false;
          return;
        }
        if (f.key === "rpm" && (v < 100 || v > 5000)) {
          errEl.textContent = v > 5000 ? "This speed looks too high. Please check the value." : "This speed looks too low. Please check the value.";
          ok = false;
        } else if (f.key === "torque" && (v < 0 || v > 150)) {
          errEl.textContent = v < 0 ? "Work load cannot be below zero." : "This work load looks too high. Please check the value.";
          ok = false;
        } else if (f.key === "tool_wear" && (v < 0 || v > 400)) {
          errEl.textContent = v < 0 ? "Tool usage cannot be below zero." : "Tool usage looks too high. Please check the value.";
          ok = false;
        }
      });
      return ok;
    }

    function collectPayload() {
      return {
        machine_name: document.getElementById("inp_name").value.trim(),
        type: selectedType,
        temp_unit: tempUnit,
        air_temp: document.getElementById("num_air_temp").value,
        process_temp: document.getElementById("num_process_temp").value,
        rpm: document.getElementById("num_rpm").value,
        torque: document.getElementById("num_torque").value,
        tool_wear: document.getElementById("num_tool_wear").value,
      };
    }

    function applyOptimisticUi(payload) {
      if (!lastGoodResult || !ruleConfig.hdf) return;
      const opt = optimisticCompute(payload, ruleConfig, labels);
      const nextLvl = applyHysteresis(opt.risk_percent, currentLevel, ruleConfig);

      // Rotate needle & update count immediately at 60fps
      const needle = document.getElementById("gaugeNeedleGroup");
      if (needle) {
        const deg = -90 + (opt.risk_percent / 100) * 180;
        needle.style.transform = `rotate(${deg.toFixed(1)}deg)`;
      }
      const numEl = document.getElementById("riskCountNum");
      if (numEl) numEl.textContent = String(opt.risk_percent);
      const sb = document.getElementById("stickyPct");
      if (sb) sb.textContent = `${opt.risk_percent}%`;

      // Update cause meters smoothly using scaleX
      const fills = document.querySelectorAll("#causeMetersHost .meter-fill");
      const heads = document.querySelectorAll("#causeMetersHost .cause-head strong");
      if (fills.length === opt.per_cause.length) {
        opt.per_cause.forEach((c, idx) => {
          fills[idx].style.transform = `scaleX(${(c.score / 100).toFixed(3)})`;
          if (heads[idx]) heads[idx].textContent = `${c.score}%`;
        });
      }
      currentLevel = nextLvl;
    }

    async function handleSave() {
      try {
        await API.saveCheck(collectPayload());
        showToast("Saved check to History");
      } catch (err) {
        showToast(err.message);
      }
    }

    function wireWhatIfButtons() {
      resultBody.querySelectorAll(".btn-apply-whatif").forEach((btn) => {
        btn.addEventListener("click", () => {
          const key = btn.dataset.key;
          const targetVal = parseFloat(btn.dataset.val);
          const numEl = document.getElementById(`num_${key}`);
          const rngEl = document.getElementById(`rng_${key}`);
          if (!numEl || !rngEl) return;

          // If °C is active and applying a K suggestion, convert cleanly
          let finalTarget = targetVal;
          if (tempUnit === "C" && (key === "air_temp" || key === "process_temp")) {
            finalTarget = +(targetVal - 273.15).toFixed(1);
          }

          lastTouchedKey = key;
          const startVal = parseFloat(numEl.value) || finalTarget;
          if (reducedMotion()) {
            numEl.value = finalTarget;
            rngEl.value = finalTarget;
            runServerPrediction();
            return;
          }

          const t0 = performance.now();
          function animSlider(now) {
            const p = Math.min((now - t0) / 300, 1);
            const cur = startVal + (finalTarget - startVal) * (1 - Math.pow(1 - p, 2));
            const rounded = key === "rpm" || key === "tool_wear" ? Math.round(cur) : +cur.toFixed(1);
            numEl.value = rounded;
            rngEl.value = rounded;
            if (p < 1) {
              requestAnimationFrame(animSlider);
            } else {
              numEl.value = finalTarget;
              rngEl.value = finalTarget;
              runServerPrediction();
            }
          }
          requestAnimationFrame(animSlider);
        });
      });
    }

    async function refreshRiskCurve(payload) {
      if (activeSweepCtrl) activeSweepCtrl.abort();
      activeSweepCtrl = new AbortController();
      try {
        const sweepData = await API.sweep(lastTouchedKey, payload, activeSweepCtrl.signal);
        renderRiskCurveSvg(document.getElementById("riskCurveHost"), sweepData, ruleConfig);
      } catch (_err) {}
    }

    async function runServerPrediction() {
      if (!validateInputs()) return;

      const payload = collectPayload();
      const myReqId = ++reqCounter;

      if (activePredictCtrl) activePredictCtrl.abort();
      activePredictCtrl = new AbortController();

      let slowTimer = setTimeout(() => {
        if (myReqId === reqCounter) {
          pillBar.innerHTML = `<span class="info-pill">Warming up, one moment...</span>`;
        }
      }, 950);

      try {
        const res = await API.predict(payload, activePredictCtrl.signal);
        clearTimeout(slowTimer);
        if (myReqId !== reqCounter) return; // Stale response ignored

        pillBar.innerHTML = "";
        const prevLevel = currentLevel;
        const stabilizedLevel = applyHysteresis(res.risk_percent, prevLevel, ruleConfig);
        res.level = stabilizedLevel;
        res.status_label = stabilizedLevel.toUpperCase();
        currentLevel = stabilizedLevel;
        lastGoodResult = res;

        renderFullResultCard(res, {
          showSaveButton: true,
          onSave: handleSave,
          container: resultBody,
        });
        animateRiskCount(res.risk_percent);
        updateInputHealthBadges(res.distance_to_limit);
        updateStickyMobileBar(res);
        wireWhatIfButtons();
        refreshRiskCurve(payload);

        // Gentle 2-cycle pulse & mobile haptic ONLY when entering DANGER
        if (stabilizedLevel === "danger" && prevLevel !== "danger") {
          if (!reducedMotion()) {
            resultCard.classList.remove("danger-pulse");
            void resultCard.offsetWidth;
            resultCard.classList.add("danger-pulse");
          }
          if (typeof navigator.vibrate === "function") {
            try {
              navigator.vibrate(30);
            } catch (_e) {}
          }
        }
      } catch (err) {
        clearTimeout(slowTimer);
        if (err.name === "AbortError") return;
        // Keep last good result visible if offline / network issue
        if (lastGoodResult) {
          pillBar.innerHTML = `<span class="info-pill">Offline: showing last result</span>`;
        } else {
          resultBody.innerHTML = `<p class="inline-error">${escapeHtml(err.message)}</p>`;
        }
      }
    }

    function schedulePrediction() {
      if (validateInputs()) {
        applyOptimisticUi(collectPayload());
      }
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(runServerPrediction, 120);
    }

    function loadExample(ex) {
      if (tempUnit !== "K") {
        unitSel.value = "K";
        updateUnitLabelsAndValues("K");
      }
      document.getElementById("inp_name").value = ex.machine_name || "";
      setType(ex.type || "M");
      fields.forEach((f) => {
        const v = ex[f.key];
        document.getElementById(`num_${f.key}`).value = v;
        document.getElementById(`rng_${f.key}`).value = v;
        document.getElementById(`err_${f.key}`).textContent = "";
      });
      runServerPrediction();
    }

    fields.forEach((f) => {
      const rng = document.getElementById(`rng_${f.key}`);
      const num = document.getElementById(`num_${f.key}`);
      rng.addEventListener("input", () => {
        lastTouchedKey = f.key;
        num.value = rng.value;
        schedulePrediction();
      });
      // Fire immediately on slider release
      rng.addEventListener("change", () => {
        lastTouchedKey = f.key;
        clearTimeout(debounceTimer);
        runServerPrediction();
      });
      num.addEventListener("input", () => {
        lastTouchedKey = f.key;
        const val = parseFloat(num.value);
        if (!Number.isNaN(val)) {
          rng.value = Math.min(Math.max(val, parseFloat(rng.min)), parseFloat(rng.max));
        }
        schedulePrediction();
      });
    });

    root.querySelectorAll(".type-pill").forEach((b) => {
      b.addEventListener("click", () => {
        setType(b.dataset.type);
        clearTimeout(debounceTimer);
        runServerPrediction();
      });
    });

    unitSel.addEventListener("change", () => {
      updateUnitLabelsAndValues(unitSel.value);
      clearTimeout(debounceTimer);
      runServerPrediction();
    });

    document.getElementById("exHealthy").addEventListener("click", () => loadExample(examples.healthy));
    document.getElementById("exOverheat").addEventListener("click", () => loadExample(examples.overheating));
    document.getElementById("exWorn").addEventListener("click", () => loadExample(examples.worn));
    document.getElementById("btnReset").addEventListener("click", () => loadExample({ ...defaults, machine_name: "" }));

    document.getElementById("mobileStickyResult")?.addEventListener("click", () => {
      resultCard.scrollIntoView({ behavior: "smooth" });
    });

    runServerPrediction();
  },
};

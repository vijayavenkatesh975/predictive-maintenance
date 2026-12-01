/**
 * Page 1: "Check a Machine" (Home page)
 * Real-time debounced (300ms) prediction with synced sliders + number boxes,
 * AbortController to cancel stale calls, plain-language result card, and explicit Save Check.
 */

window.Pages = window.Pages || {};

function renderPlainResultCard(container, res, options = {}) {
  const { showSaveButton = false, onSave = null, saving = false } = options;
  const lvl = res.level || "safe";
  const pct = res.risk_percent ?? 0;
  const causes = res.likely_causes || [];
  const factors = res.top_factors || [];
  const warnings = res.warnings || [];

  container.innerHTML = `
    <div class="traffic-banner ${lvl}">
      <div class="traffic-icon">${statusIconSvg(lvl)}</div>
      <div>
        <div class="traffic-label">${escapeHtml(res.status_label || lvl.toUpperCase())}</div>
        <div class="traffic-headline">${escapeHtml(res.headline || "")}</div>
      </div>
    </div>

    <div class="risk-headline">${pct}% chance of trouble</div>
    <div class="gauge-track" role="progressbar" aria-valuenow="${pct}" aria-valuemin="0" aria-valuemax="100" aria-label="Chance of trouble">
      <div class="gauge-fill ${lvl}" style="width:${Math.min(100, Math.max(2, pct))}%"></div>
    </div>

    ${
      warnings.length
        ? `<div class="helper-text" style="color:var(--watch);font-weight:600;margin-bottom:0.75rem">${escapeHtml(warnings[0])}</div>`
        : ""
    }

    <div class="result-section">
      <h3>What is likely wrong</h3>
      ${
        causes.length
          ? `<ul class="result-list">${causes.map((c) => `<li><strong>${escapeHtml(c.plain_name)}</strong></li>`).join("")}</ul>`
          : `<p style="margin:0;color:var(--muted)">No obvious problem spotted right now.</p>`
      }
    </div>

    <div class="result-section">
      <h3>What to do</h3>
      ${
        causes.length
          ? `<ul class="result-list">${causes.map((c) => `<li>${escapeHtml(c.action)}</li>`).join("")}</ul>`
          : `<p style="margin:0">${escapeHtml(res.headline)}</p>`
      }
    </div>

    <div class="result-section">
      <h3>Why this result</h3>
      <ul class="result-list">
        ${factors.map((f) => `<li>${escapeHtml(f.message)}</li>`).join("")}
      </ul>
    </div>

    ${
      showSaveButton
        ? `<div class="result-section">
            <button id="btnSaveCheck" class="btn btn-primary" type="button" ${saving ? "disabled" : ""}>
              ${saving ? "Saving..." : "Save this check"}
            </button>
          </div>`
        : ""
    }

    <p class="disclaimer-note">${escapeHtml(res.disclaimer || "This is an estimate based on sample data, not a guarantee.")}</p>
  `;

  if (showSaveButton && onSave) {
    document.getElementById("btnSaveCheck")?.addEventListener("click", onSave);
  }
}

window.Pages.check = {
  async render(root) {
    root.innerHTML = `<div class="card"><p>Loading machine check tool...</p></div>`;

    let rangesData;
    try {
      rangesData = await API.getRanges();
    } catch (err) {
      root.innerHTML = `<div class="card"><p class="inline-error">${escapeHtml(err.message)}</p></div>`;
      return;
    }

    const fields = rangesData.fields || [];
    const examples = rangesData.examples || {};
    const defaults = examples.healthy || {
      machine_name: "",
      type: "M",
      temp_unit: "K",
      air_temp: 299.5,
      process_temp: 309.8,
      rpm: 1540,
      torque: 39.5,
      tool_wear: 60,
    };

    root.innerHTML = `
      <h1>Check a Machine</h1>
      <p class="lead">Move any slider or type a number to see right away if a machine needs attention.</p>

      <div class="check-layout">
        <section class="card" aria-label="Machine readings">
          <div class="btn-row" style="margin-bottom:1.1rem">
            <span style="font-weight:600;margin-right:0.25rem">Try an example:</span>
            <button type="button" class="btn btn-secondary btn-sm" id="exHealthy">Healthy machine</button>
            <button type="button" class="btn btn-secondary btn-sm" id="exOverheat">Overheating machine</button>
            <button type="button" class="btn btn-secondary btn-sm" id="exWorn">Worn-out tool</button>
            <button type="button" class="btn btn-secondary btn-sm" id="btnReset">Reset</button>
          </div>

          <div class="input-block">
            <div class="input-top">
              <label for="inp_name">Machine name (optional)</label>
            </div>
            <input id="inp_name" type="text" placeholder="e.g. Line A Cutter">
            <div class="helper-text">Give this check a name if you want to save it to History.</div>
          </div>

          <div class="input-block">
            <div class="input-top">
              <label id="typeGroupLabel">Machine type (Light / Medium / Heavy)</label>
            </div>
            <div class="type-pills" role="group" aria-labelledby="typeGroupLabel">
              <button type="button" class="type-pill" data-type="L">Light (L)</button>
              <button type="button" class="type-pill active" data-type="M">Medium (M)</button>
              <button type="button" class="type-pill" data-type="H">Heavy (H)</button>
            </div>
            <div class="helper-text">Pick the quality grade of the machine</div>
          </div>

          <div class="input-block">
            <div class="input-top">
              <label for="inp_unit">Temperature unit</label>
            </div>
            <select id="inp_unit" aria-label="Temperature unit">
              <option value="K" selected>Kelvin (K) — used by sample data</option>
              <option value="C">Celsius (°C)</option>
            </select>
          </div>

          <div id="slidersHost">
            ${fields
              .map(
                (f) => `
              <div class="input-block" data-key="${escapeHtml(f.key)}">
                <div class="input-top">
                  <label for="num_${escapeHtml(f.key)}">${escapeHtml(f.label)} (<span class="unit-tag" data-key="${escapeHtml(f.key)}">${escapeHtml(f.unit)}</span>)</label>
                </div>
                <div class="slider-row">
                  <input id="rng_${escapeHtml(f.key)}" type="range" min="${f.slider_min}" max="${f.slider_max}" step="${f.step}" value="${defaults[f.key]}" aria-label="${escapeHtml(f.label)} slider">
                  <input id="num_${escapeHtml(f.key)}" type="number" step="${f.step}" value="${defaults[f.key]}" aria-label="${escapeHtml(f.label)} value">
                </div>
                <div class="helper-text" id="help_${escapeHtml(f.key)}">${escapeHtml(f.helper)}</div>
                <div class="inline-error" id="err_${escapeHtml(f.key)}" role="alert"></div>
              </div>`
              )
              .join("")}
          </div>
        </section>

        <section class="card sticky-result result-card" aria-live="polite" aria-label="Machine health result">
          <div id="loadingIndicator" class="loading-pill" style="display:none">Checking...</div>
          <div id="resultBody">
            <p class="lead">Calculating initial check...</p>
          </div>
        </section>
      </div>
    `;

    let selectedType = defaults.type || "M";
    let tempUnit = "K";
    let debounceTimer = null;
    let activeController = null;
    let lastPayload = null;

    const resultCard = root.querySelector(".result-card");
    const resultBody = document.getElementById("resultBody");
    const loadingPill = document.getElementById("loadingIndicator");
    const unitSel = document.getElementById("inp_unit");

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
        const tag = root.querySelector(`.unit-tag[data-key="${k}"]`);
        const help = document.getElementById(`help_${k}`);
        const field = fields.find((f) => f.key === k);
        const cur = parseFloat(num.value);
        if (nextUnit === "C") {
          rng.min = (field.slider_min - 273.15).toFixed(0);
          rng.max = (field.slider_max - 273.15).toFixed(0);
          if (!Number.isNaN(cur)) {
            const converted = (cur - 273.15).toFixed(1);
            num.value = converted;
            rng.value = converted;
          }
          if (tag) tag.textContent = "°C";
          if (help) help.textContent = `Normal: ${Math.round(field.min - 273.15)} to ${Math.round(field.max - 273.15)} °C`;
        } else {
          rng.min = field.slider_min;
          rng.max = field.slider_max;
          if (!Number.isNaN(cur)) {
            const converted = (cur + 273.15).toFixed(1);
            num.value = converted;
            rng.value = converted;
          }
          if (tag) tag.textContent = "K";
          if (help) help.textContent = field.helper;
        }
      });
      tempUnit = nextUnit;
    }

    function validateClientInputs() {
      let ok = true;
      fields.forEach((f) => {
        const numEl = document.getElementById(`num_${f.key}`);
        const errEl = document.getElementById(`err_${f.key}`);
        errEl.textContent = "";
        const v = parseFloat(numEl.value);
        if (Number.isNaN(v)) {
          errEl.textContent = "Please enter a number.";
          ok = false;
          return;
        }
        if (f.key === "rpm" && v > 5000) {
          errEl.textContent = "This speed looks too high. Please check the value.";
          ok = false;
        } else if (f.key === "rpm" && v < 100) {
          errEl.textContent = "This speed looks too low. Please check the value.";
          ok = false;
        } else if (f.key === "torque" && (v < 0 || v > 150)) {
          errEl.textContent = v < 0 ? "Work load cannot be below zero." : "This work load looks too high. Please check the value.";
          ok = false;
        } else if (f.key === "tool_wear" && (v < 0 || v > 400)) {
          errEl.textContent = v < 0 ? "Tool usage time cannot be below zero." : "Tool usage looks too high. Please check the value.";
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

    async function handleSave() {
      if (!lastPayload) return;
      try {
        await API.saveCheck(collectPayload());
        showToast("Check saved to History");
      } catch (err) {
        showToast(err.message);
      }
    }

    async function runPrediction() {
      if (!validateClientInputs()) return;

      if (activeController) {
        activeController.abort();
      }
      activeController = new AbortController();

      resultCard.classList.add("loading");
      loadingPill.style.display = "inline-block";

      const payload = collectPayload();
      lastPayload = payload;

      try {
        const res = await API.predict(payload, activeController.signal);
        renderPlainResultCard(resultBody, res, {
          showSaveButton: true,
          onSave: handleSave,
        });
      } catch (err) {
        if (err.name === "AbortError") return;
        resultBody.innerHTML = `<p class="inline-error">${escapeHtml(err.message)}</p>`;
      } finally {
        resultCard.classList.remove("loading");
        loadingPill.style.display = "none";
      }
    }

    function schedulePrediction() {
      clearTimeout(debounceTimer);
      debounceTimer = setTimeout(runPrediction, 300);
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
      runPrediction();
    }

    // Wire sliders and synced number boxes
    fields.forEach((f) => {
      const rng = document.getElementById(`rng_${f.key}`);
      const num = document.getElementById(`num_${f.key}`);
      rng.addEventListener("input", () => {
        num.value = rng.value;
        schedulePrediction();
      });
      num.addEventListener("input", () => {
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
        schedulePrediction();
      });
    });

    unitSel.addEventListener("change", () => {
      updateUnitLabelsAndValues(unitSel.value);
      schedulePrediction();
    });

    document.getElementById("exHealthy").addEventListener("click", () => loadExample(examples.healthy));
    document.getElementById("exOverheat").addEventListener("click", () => loadExample(examples.overheating));
    document.getElementById("exWorn").addEventListener("click", () => loadExample(examples.worn));
    document.getElementById("btnReset").addEventListener("click", () => {
      loadExample({ ...defaults, machine_name: "" });
    });

    // Run initial prediction right away
    runPrediction();
  },
};

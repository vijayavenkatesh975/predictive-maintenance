/**
 * Page: Machine Failure Prediction (#/predict)
 * Manual 6-feature input with Machine ID, C/K unit toggle, Analyze Machine & Clear Inputs.
 */

window.Pages = window.Pages || {};

window.Pages.predict = {
  title: "Machine Failure Prediction",

  async render(root) {
    root.innerHTML = `
      <div class="banner banner-info">
        <strong>Dataset Note:</strong> Trained on the synthetic <strong>UCI AI4I 2020</strong> dataset.
        <code>Type</code> (L / M / H) represents <strong>product quality variants</strong> in the original dataset, not machine categories.
        Values outside dataset min–max are accepted without clipping and flagged in the Data Quality banner.
      </div>

      <div class="predict-split">
        <div class="card">
          <div class="card-header">
            <h3 class="card-title">Manual Sensor Inputs</h3>
            <span class="chip chip-info" id="unitChip">Temp Unit: Kelvin (K)</span>
          </div>

          <form id="predictForm" class="form-grid" novalidate>
            <div class="form-field">
              <label for="f_mid">Machine ID</label>
              <input id="f_mid" type="text" value="MANUAL-M1" placeholder="e.g. MACHINE_001 or CNC-7" required>
            </div>

            <div class="form-field">
              <label for="f_type">Product Quality Variant (Type)</label>
              <select id="f_type">
                <option value="L">L — Low quality variant (~60%)</option>
                <option value="M" selected>M — Medium quality variant (~30%)</option>
                <option value="H">H — High quality variant (~10%)</option>
              </select>
            </div>

            <div class="form-field">
              <label for="f_unit">Temperature Input Unit</label>
              <select id="f_unit">
                <option value="K" selected>Kelvin (K)</option>
                <option value="C">Celsius (°C) — auto-converted to K</option>
              </select>
            </div>

            <div class="form-field">
              <label for="f_air">Air Temperature (<span class="temp-unit-label">K</span>)</label>
              <input id="f_air" type="number" step="0.1" value="300.0" required>
            </div>

            <div class="form-field">
              <label for="f_proc">Process Temperature (<span class="temp-unit-label">K</span>)</label>
              <input id="f_proc" type="number" step="0.1" value="310.0" required>
            </div>

            <div class="form-field">
              <label for="f_speed">Rotational Speed (RPM)</label>
              <input id="f_speed" type="number" step="1" value="1500" required>
            </div>

            <div class="form-field">
              <label for="f_torque">Torque (Nm)</label>
              <input id="f_torque" type="number" step="0.1" value="40.0" required>
            </div>

            <div class="form-field">
              <label for="f_wear">Tool Wear (Minutes)</label>
              <input id="f_wear" type="number" step="1" value="100" required>
            </div>

            <div class="btn-row">
              <button type="submit" id="btnAnalyze" class="btn btn-primary">Analyze Machine</button>
              <button type="button" id="btnClear" class="btn btn-secondary">Clear Inputs</button>
            </div>
            <div id="predictErr" class="small" style="color:var(--bad);font-weight:600" role="alert"></div>
          </form>
        </div>

        <div id="predictResultArea" aria-live="polite">
          <div class="card">
            <h3 class="card-title">Ready for Analysis</h3>
            <p class="muted">
              Enter sensor readings on the left and click <strong>Analyze Machine</strong> to run validation,
              calibration, SHAP explainability, heuristic checks, and SQLite logging.
            </p>
            <div class="btn-row">
              <button type="button" class="btn btn-secondary btn-sm" id="presetHealthy">Load Healthy Sample</button>
              <button type="button" class="btn btn-secondary btn-sm" id="presetRisk">Load High-Wear Risk Sample</button>
              <button type="button" class="btn btn-secondary btn-sm" id="presetOod">Load Out-of-Distribution Sample</button>
            </div>
          </div>
        </div>
      </div>
    `;

    const unitSel = document.getElementById("f_unit");
    const airIn = document.getElementById("f_air");
    const procIn = document.getElementById("f_proc");
    const unitChip = document.getElementById("unitChip");
    const resultArea = document.getElementById("predictResultArea");
    const errBox = document.getElementById("predictErr");
    let currentUnit = "K";

    unitSel.addEventListener("change", () => {
      const next = unitSel.value;
      if (next === currentUnit) return;
      const a = parseFloat(airIn.value);
      const p = parseFloat(procIn.value);
      if (next === "C") {
        if (!Number.isNaN(a)) airIn.value = (a - 273.15).toFixed(2);
        if (!Number.isNaN(p)) procIn.value = (p - 273.15).toFixed(2);
        unitChip.textContent = "Temp Unit: Celsius (°C)";
        document.querySelectorAll(".temp-unit-label").forEach((el) => (el.textContent = "°C"));
      } else {
        if (!Number.isNaN(a)) airIn.value = (a + 273.15).toFixed(2);
        if (!Number.isNaN(p)) procIn.value = (p + 273.15).toFixed(2);
        unitChip.textContent = "Temp Unit: Kelvin (K)";
        document.querySelectorAll(".temp-unit-label").forEach((el) => (el.textContent = "K"));
      }
      currentUnit = next;
    });

    document.getElementById("btnClear").addEventListener("click", () => {
      document.getElementById("f_mid").value = "";
      airIn.value = "";
      procIn.value = "";
      document.getElementById("f_speed").value = "";
      document.getElementById("f_torque").value = "";
      document.getElementById("f_wear").value = "";
      errBox.textContent = "";
    });

    document.getElementById("presetHealthy").addEventListener("click", () => {
      unitSel.value = "K";
      currentUnit = "K";
      unitChip.textContent = "Temp Unit: Kelvin (K)";
      document.querySelectorAll(".temp-unit-label").forEach((el) => (el.textContent = "K"));
      document.getElementById("f_mid").value = "CNC-TEST-1";
      document.getElementById("f_type").value = "M";
      airIn.value = "300.0";
      procIn.value = "310.0";
      document.getElementById("f_speed").value = "1500";
      document.getElementById("f_torque").value = "40.0";
      document.getElementById("f_wear").value = "100";
    });

    document.getElementById("presetRisk").addEventListener("click", () => {
      unitSel.value = "K";
      currentUnit = "K";
      unitChip.textContent = "Temp Unit: Kelvin (K)";
      document.querySelectorAll(".temp-unit-label").forEach((el) => (el.textContent = "K"));
      document.getElementById("f_mid").value = "CNC-RISK-1";
      document.getElementById("f_type").value = "L";
      airIn.value = "300.5";
      procIn.value = "310.8";
      document.getElementById("f_speed").value = "1300";
      document.getElementById("f_torque").value = "65.0";
      document.getElementById("f_wear").value = "220";
    });

    document.getElementById("presetOod").addEventListener("click", () => {
      unitSel.value = "K";
      currentUnit = "K";
      unitChip.textContent = "Temp Unit: Kelvin (K)";
      document.querySelectorAll(".temp-unit-label").forEach((el) => (el.textContent = "K"));
      document.getElementById("f_mid").value = "TURBINE-OOD";
      document.getElementById("f_type").value = "H";
      airIn.value = "335.0";
      procIn.value = "350.0";
      document.getElementById("f_speed").value = "3100";
      document.getElementById("f_torque").value = "88.0";
      document.getElementById("f_wear").value = "270";
    });

    document.getElementById("predictForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      errBox.textContent = "";
      const btn = document.getElementById("btnAnalyze");

      const payload = {
        machine_id: document.getElementById("f_mid").value.trim(),
        type: document.getElementById("f_type").value,
        temp_unit: unitSel.value,
        air_temperature: airIn.value,
        process_temperature: procIn.value,
        rotational_speed: document.getElementById("f_speed").value,
        torque: document.getElementById("f_torque").value,
        tool_wear: document.getElementById("f_wear").value,
      };

      btn.disabled = true;
      btn.textContent = "Analyzing...";
      try {
        const res = await API.predict(payload);
        renderPredictionResultView(resultArea, res);
        showToast(`Scored ${res.machine_id}: ${res.health_status} (${res.failure_probability_pct}%)`, res.health_status === "CRITICAL" ? "bad" : res.health_status === "WARNING" ? "warn" : "ok");
      } catch (err) {
        errBox.textContent = err.message;
        showToast(err.message, "bad");
      } finally {
        btn.disabled = false;
        btn.textContent = "Analyze Machine";
      }
    });
  },
};

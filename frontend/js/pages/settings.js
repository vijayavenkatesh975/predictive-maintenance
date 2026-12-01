/**
 * Page: Settings & About (#/settings)
 * Editable risk thresholds, simulator defaults, dataset documentation, and honest ML limitations.
 */

window.Pages = window.Pages || {};

window.Pages.settings = {
  title: "Settings & About",

  async render(root) {
    const settings = await API.getSettings();

    root.innerHTML = `
      <div class="grid-2" style="margin-bottom:1.25rem">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Health Threshold &amp; Simulator Settings</h3></div>
          <div class="banner banner-warn small">
            These thresholds are <strong>application-level demonstration thresholds</strong>, not validated universal industrial safety limits.
          </div>
          <form id="settingsForm" class="form-grid">
            <div class="form-field">
              <label for="s_healthy">Healthy Upper Threshold (%) — below/equal is HEALTHY</label>
              <input id="s_healthy" type="number" step="1" min="5" max="80" value="${escapeHtml(settings.healthy_max_pct)}" required>
            </div>
            <div class="form-field">
              <label for="s_warn">Warning Upper Threshold (%) — above is CRITICAL</label>
              <input id="s_warn" type="number" step="1" min="10" max="95" value="${escapeHtml(settings.warning_max_pct)}" required>
            </div>
            <div class="form-field">
              <label for="s_int">Default Simulator Interval (1–10 sec)</label>
              <input id="s_int" type="number" step="1" min="1" max="10" value="${escapeHtml(settings.sim_interval_sec)}" required>
            </div>
            <button type="submit" class="btn btn-primary">Save Settings</button>
          </form>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Future Industrial Integration Readiness</h3></div>
          <p class="small">
            The prediction pipeline is decoupled from the software simulator. External PLCs, MQTT bridges, or industrial gateways
            can post live telemetry directly to:
          </p>
          <pre style="background:var(--bg);padding:0.75rem;border-radius:8px;overflow-x:auto;font-size:0.8rem">POST /api/sensor/readings
{
  "machine_id": "MACHINE_001",
  "type": "M",
  "air_temperature": 300.5,
  "process_temperature": 310.8,
  "rotational_speed": 1500,
  "torque": 42.5,
  "tool_wear": 120
}</pre>
          <p class="small muted" style="margin-bottom:0">
            Note: No physical PLC or MQTT broker is currently connected; live dashboard streams are clearly labeled <strong>SIMULATED DATA</strong>.
          </p>
        </div>
      </div>

      <div class="card">
        <div class="card-header"><h3 class="card-title">About the Dataset, Preprocessing &amp; ML Limitations</h3></div>
        <ul style="padding-left:1.25rem;margin:0;display:grid;gap:0.55rem">
          <li><strong>Synthetic Dataset:</strong> Models are trained on the <em>UCI AI4I 2020 Predictive Maintenance Dataset</em> (10,000 synthetic milling cycles). Predictions reflect patterns in synthetic data and must be retrained/validated on target factory equipment before production deployment.</li>
          <li><strong>Intentional Removal of 27 Contradictory Rows:</strong> Raw AI4I 2020 contains 27 rows where <code>Machine failure = 1</code> with no failure mode flag set, or <code>Machine failure = 0</code> with a failure flag set. <code>ml/preprocessing.py</code> removes these 27 contradictory rows intentionally, yielding 9,973 clean cycles (330 failures, 3.31%).</li>
          <li><strong>Product Quality Variants (Type L / M / H):</strong> In the AI4I 2020 dataset, <code>Type</code> represents product quality variants (Low/Medium/High), not physical machine categories.</li>
          <li><strong>No Time-to-Failure Guarantee:</strong> Because each AI4I row is a static snapshot rather than continuous time-series failure runs, this model outputs calibrated instantaneous failure probability, not remaining useful life (RUL) or time-to-failure guarantees.</li>
          <li><strong>Leak-Free Pipeline &amp; Calibration:</strong> Stratified 80/20 splitting occurs prior to any scaling or SMOTE resampling. Scaling and SMOTE (<code>sampling_strategy=0.25</code>) reside strictly inside <code>imblearn.pipeline.Pipeline</code> CV folds, followed by probability calibration.</li>
        </ul>
      </div>
    `;

    document.getElementById("settingsForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await API.saveSettings({
          healthy_max_pct: document.getElementById("s_healthy").value,
          warning_max_pct: document.getElementById("s_warn").value,
          sim_interval_sec: document.getElementById("s_int").value,
        });
        showToast("Settings saved to SQLite", "ok");
      } catch (err) {
        showToast(err.message, "bad");
      }
    });
  },
};

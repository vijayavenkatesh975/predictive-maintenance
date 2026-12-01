/**
 * Page: Instructions & System Guide (#/instructions)
 * Complete walkthrough of problem statement, architecture, inputs, data analysis, ML pipeline, and outputs.
 */

window.Pages = window.Pages || {};

window.Pages.instructions = {
  title: "Instructions & Complete System Guide",

  async render(root) {
    root.innerHTML = skeletonGrid(3);

    try {
      const [perf, stats] = await Promise.all([
        API.getModelPerformance(),
        API.getTrainingStats(),
      ]);

      const metrics = perf.metrics || {};
      const bestName = metrics.best || "RFC";
      const bestMetrics = (metrics.models || {})[bestName] || {};
      const cal = metrics.calibration || {};
      const fstats = stats.features || {};
      const modes = metrics.failure_mode_models || {};

      root.innerHTML = `
        <div class="banner banner-info">
          <strong>Welcome to the System Guide:</strong> Everything on this page explains what this platform is,
          how the machine learning pipeline works, what each input and output means, and how to interpret every dashboard chart.
          All dataset ranges and model statistics below are loaded live from the backend.
        </div>

        <!-- 1. Problem Statement & Goal -->
        <div class="card" style="margin-bottom:1.25rem">
          <div class="card-header">
            <h3 class="card-title">1. What This Project Is — Problem Statement &amp; Goal</h3>
            <span class="chip chip-info">Architecture Overview</span>
          </div>
          <p>
            <strong>Problem Statement:</strong> Unplanned industrial equipment breakdowns cause expensive production downtime,
            damaged tooling, safety hazards, and reactive emergency maintenance. Traditional fixed-schedule maintenance either
            services healthy machines too early or misses sudden load/thermal failures between inspections.
          </p>
          <p>
            <strong>Project Goal:</strong> Predict the probability of imminent machine failure from live or manual sensor telemetry
            <strong>before</strong> a breakdown occurs, classify machine health, explain <em>why</em> risk is elevated using
            Explainable AI (SHAP), recommend actionable inspections, and log every event to SQLite for live fleet monitoring and analytics.
          </p>
          <div style="background:var(--bg);padding:0.9rem 1rem;border-radius:10px;border:1px solid var(--line);font-family:monospace;font-size:0.84rem;overflow-x:auto">
            Sensor Inputs (Manual Form / Live Simulator / External PLC API)
            &rarr; Input Validation &amp; Unit Conversion (°C &rarr; K)
            &rarr; Data Quality Check vs. Training Stats (Normal / Unusual / OOD / Invalid)
            &rarr; Leak-Free ML Pipeline (StandardScaler &rarr; Classifier) + Probability Calibration
            &rarr; Health Status (HEALTHY / WARNING / CRITICAL)
            &rarr; SHAP TreeExplainer + AI4I Physical Heuristics + Maintenance Recommendations
            &rarr; SQLite Storage (machines, sensor_readings, predictions, alerts)
            &rarr; Dynamic Dashboards, Live Trends &amp; Alert Workflow
          </div>
        </div>

        <!-- 2. Inputs Explained -->
        <div class="card" style="margin-bottom:1.25rem">
          <div class="card-header">
            <h3 class="card-title">2. What Are the Inputs? (The 6 Model Features + Controls)</h3>
          </div>
          <p class="small muted" style="margin-top:0">
            Trained on the synthetic <strong>UCI AI4I 2020 Predictive Maintenance Dataset</strong>
            (${escapeHtml(stats.cleaned_rows)} cleaned cycles after intentionally removing 27 contradictory label rows from 10,000 raw records;
            test set failure rate: ${((stats.test_failure_rate || 0) * 100).toFixed(2)}%).
            <strong>Important:</strong> Observed dataset min–max ranges below are <em>not</em> universal physical safety limits; values outside
            these ranges are accepted without clipping and flagged with a Data Quality warning.
          </p>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Input Field</th>
                  <th>Meaning &amp; Physical Role</th>
                  <th>Unit</th>
                  <th>Training Min – Max</th>
                  <th>Central 1%–99% (p1–p99)</th>
                  <th>Mean ± Std</th>
                </tr>
              </thead>
              <tbody>
                <tr>
                  <td><strong>Machine ID</strong></td>
                  <td>Unique identifier for tracking telemetry history, alerts, and machine comparisons in SQLite (not a model feature).</td>
                  <td>Text</td>
                  <td>Any ID</td>
                  <td>—</td>
                  <td>—</td>
                </tr>
                ${Object.entries(fstats)
                  .map(([fname, st]) => {
                    const descMap = {
                      "Type": "Product quality variant in AI4I 2020 (L=0 Low ~60%, M=1 Medium ~30%, H=2 High ~10%). Represents product quality, NOT machine category.",
                      "Air temperature": "Ambient shop-floor air temperature surrounding the machine. Can be entered in Kelvin (K) or Celsius (°C, auto-converted to K).",
                      "Process temperature": "Internal cutting/process temperature. Small gap (Process - Air < 8.6 K) at low speed indicates poor heat dissipation.",
                      "Rotational speed": "Spindle rotational velocity. Very low speed with high torque increases overstrain and thermal risk; extreme speed affects power.",
                      "Torque": "Mechanical load applied to the shaft. High torque drives power overload and overstrain failures.",
                      "Tool wear": "Cumulative cutting tool usage time. Elevated wear (>= 200 min) sharply raises tool-wear and overstrain failure risk.",
                    };
                    return `
                    <tr>
                      <td><strong>${escapeHtml(fname)}</strong></td>
                      <td class="small">${escapeHtml(descMap[fname] || "")}</td>
                      <td>${escapeHtml(st.unit || "")}</td>
                      <td>${st.min} – ${st.max}</td>
                      <td>${st.p1} – ${st.p99}</td>
                      <td>${st.mean} ± ${st.std}</td>
                    </tr>`;
                  })
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>

        <!-- 3. How the ML Pipeline Works -->
        <div class="card" style="margin-bottom:1.25rem">
          <div class="card-header">
            <h3 class="card-title">3. How the Machine Learning &amp; Calibration Pipeline Works</h3>
            <span class="chip chip-ok">Best Model: ${escapeHtml(bestName)}</span>
          </div>
          <ol style="padding-left:1.25rem;margin:0;display:grid;gap:0.55rem">
            <li><strong>No Data Leakage:</strong> A stratified 80/20 split separates <code>${escapeHtml(stats.train_rows)}</code> training rows from <code>${escapeHtml(stats.test_rows)}</code> untouched test rows <em>before</em> any scaling or oversampling. <code>Machine failure</code> and <code>Failure Type</code> are never model inputs.</li>
            <li><strong>Class Imbalance Handling (SMOTE inside CV):</strong> Only ~3.3% of cycles are failures. <code>StandardScaler</code> and <code>SMOTE(sampling_strategy=0.25)</code> live inside an <code>imblearn.pipeline.Pipeline</code> during 5-fold cross-validation so synthetic failure samples never leak into validation or test sets.</li>
            <li><strong>F2-Optimized Model Selection:</strong> Four algorithms (KNN, SVC, Random Forest, XGBoost) are tuned via <code>GridSearchCV</code> optimizing the <strong>F2 score</strong> (which weights Recall twice as heavily as Precision so missed failures are minimized). Currently deployed: <strong>${escapeHtml(bestName)}</strong> (F2: <strong>${bestMetrics.F2}</strong>, Recall: <strong>${bestMetrics.Recall}</strong>, ROC-AUC: <strong>${bestMetrics.AUC}</strong>, PR-AUC: <strong>${bestMetrics.PR_AUC}</strong>).</li>
            <li><strong>Probability Calibration:</strong> Because SMOTE shifts training class balance from ~3.3% to 20%, raw probabilities are inflated. A <code>CalibratedClassifierCV</code> (${escapeHtml(cal.method || "sigmoid")}) rescales raw outputs back to true dataset priors (reducing test Brier score from <strong>${cal.brier_raw}</strong> to <strong>${cal.brier_calibrated}</strong>).</li>
            <li><strong>Per-Failure-Mode Classifiers:</strong> Separate leak-free binary models evaluate 5 failure modes. Only modes meeting reliability criteria (test support &ge; 10, Recall &ge; 0.50, PR-AUC &ge; 0.40) display probabilities:
              ${Object.entries(modes).map(([k, v]) => `<code>${escapeHtml(k)}</code> (${v.reliable ? "Reliable" : "Withheld"})`).join(", ")}.
            </li>
          </ol>
        </div>

        <!-- 4. Outputs Explained -->
        <div class="card" style="margin-bottom:1.25rem">
          <div class="card-header">
            <h3 class="card-title">4. What Are the Outputs? (Interpreting Every Result)</h3>
          </div>
          <div class="grid-2">
            <div>
              <h4 style="margin:0 0 0.4rem">A. Health Status &amp; Probabilities</h4>
              <ul class="small" style="padding-left:1.2rem;margin:0;display:grid;gap:0.4rem">
                <li><strong>Calibrated Failure Probability (%):</strong> Primary risk estimate aligned with real ~3.3% dataset priors. Shown on the gauge and progress bar.</li>
                <li><strong>Raw Pipeline Score (%):</strong> Uncalibrated score from the SMOTE-balanced model (shown for transparency).</li>
                <li><strong>Health Status Chip:</strong> <code>HEALTHY</code> (&le; 30%), <code>WARNING</code> (30–60%), <code>CRITICAL</code> (&gt; 60%). These are editable demonstration thresholds in Settings, not universal safety limits.</li>
                <li><strong>Important Honesty Note:</strong> Outputs are statistical estimates from synthetic patterns—not guaranteed breakdowns or time-to-failure (RUL) forecasts.</li>
              </ul>
            </div>
            <div>
              <h4 style="margin:0 0 0.4rem">B. Data Quality, SHAP &amp; Recommendations</h4>
              <ul class="small" style="padding-left:1.2rem;margin:0;display:grid;gap:0.4rem">
                <li><strong>Data Quality Status (Separate from Health):</strong>
                  <code>Normal</code> (inside p1–p99), <code>Unusual</code> (outside p1–p99), <code>Outside Training Distribution</code> (outside min–max; model extrapolation warning, value NOT clipped), or <code>Invalid</code> (missing/negative/impossible physics).</li>
                <li><strong>SHAP Feature Contributions:</strong> Red bars (<code>+</code>) push predicted failure risk UP for that exact reading; green bars (<code>-</code>) pull risk DOWN.</li>
                <li><strong>Recommendations &amp; Heuristics:</strong> Suggests cautious actions (<em>inspect</em>, <em>review</em>, <em>schedule</em>) combining SHAP drivers with 4 physical rules from AI4I documentation: Tool Wear &ge; 200 min (TWF), Temp Gap &lt; 8.6 K &amp; Speed &lt; 1380 rpm (HDF), Power outside 3,500–9,000 W (PWF), and Torque &times; Wear &gt; 11k/12k/13k (OSF).</li>
              </ul>
            </div>
          </div>
        </div>

        <!-- 5. Data Analysis & Pages Guide -->
        <div class="card" style="margin-bottom:1.25rem">
          <div class="card-header">
            <h3 class="card-title">5. Guide to Every Page &amp; Data Analysis Chart</h3>
          </div>
          <div class="grid-2">
            <div>
              <h4 style="margin:0 0 0.4rem">Navigation Pages</h4>
              <ul class="small" style="padding-left:1.2rem;margin:0;display:grid;gap:0.35rem">
                <li><strong>Overview:</strong> Live SQLite KPI counters, health doughnut, machine risk bars, calculated insight bullets, and open alerts.</li>
                <li><strong>Machine Prediction:</strong> Manual 6-input diagnostic console with °C/K conversion, presets, gauge, SHAP bars, and recommendations.</li>
                <li><strong>Live Monitoring:</strong> Real-time <strong>SIMULATED DATA</strong> stream (Start/Pause/Resume/Stop, 1–10s interval). Click any machine card for 6 live SQLite time-series charts.</li>
                <li><strong>Machine Management:</strong> Register/edit machines and compare 2+ machines side-by-side (sensors, risk, alerts, grouped chart).</li>
                <li><strong>Alerts:</strong> Filterable alert queue with Open/Acknowledged/Resolved lifecycle and duplicate prevention.</li>
                <li><strong>Prediction History:</strong> Searchable SQLite log; click <em>Open</em> on any row to reopen its full SHAP &amp; sensor breakdown.</li>
                <li><strong>Model Performance:</strong> Full 4-model test metrics, confusion matrices, ROC/PR curves, calibration reliability curve, and mode reliability status.</li>
                <li><strong>Settings &amp; About:</strong> Edit Healthy/Warning thresholds, simulator defaults, and review dataset limitations &amp; future PLC/MQTT API usage.</li>
              </ul>
            </div>
            <div>
              <h4 style="margin:0 0 0.4rem">The 10 Dynamic Analytics Charts (Computed from SQLite)</h4>
              <ol class="small" style="padding-left:1.2rem;margin:0;display:grid;gap:0.3rem">
                <li><strong>Machine Health Distribution:</strong> Count of machines currently Healthy, Warning, or Critical.</li>
                <li><strong>Failure vs Non-Failure Predictions:</strong> Total normal vs flagged predictions recorded in SQLite.</li>
                <li><strong>Failure Probability Distribution:</strong> Histogram of calibrated probabilities across 10% buckets.</li>
                <li><strong>Sensor Temperature Trends:</strong> Recent Air vs Process temperature readings over time.</li>
                <li><strong>Torque Trends:</strong> Recent rotational torque trajectory (Nm) across readings.</li>
                <li><strong>Rotational Speed Trends:</strong> Recent spindle speed trajectory (RPM) across readings.</li>
                <li><strong>Tool Wear Distribution:</strong> Histogram of reading counts across tool wear stages (0–250+ min).</li>
                <li><strong>Machine-wise Risk Comparison:</strong> Latest calibrated failure risk (%) ranked per machine.</li>
                <li><strong>Daily Prediction Activity:</strong> Daily volume of total predictions vs predicted failure cases.</li>
                <li><strong>Failure Mode Distribution:</strong> Average probability across reliable failure modes (HDF, PWF, OSF) only.</li>
              </ol>
            </div>
          </div>
        </div>

        <!-- 6. Quick Start Actions -->
        <div class="card">
          <div class="card-header"><h3 class="card-title">6. Try It Now</h3></div>
          <div class="btn-row">
            <a href="#/predict" class="btn btn-primary">Go to Machine Prediction</a>
            <a href="#/live" class="btn btn-secondary">Start Live Monitoring Simulator</a>
            <a href="#/analytics" class="btn btn-secondary">Explore Dynamic Analytics</a>
            <a href="#/models" class="btn btn-secondary">Inspect Model Performance</a>
          </div>
        </div>
      `;
    } catch (err) {
      root.innerHTML = `<div class="banner banner-bad">Failed to load instructions metadata: ${escapeHtml(err.message)}</div>`;
    }
  },
};

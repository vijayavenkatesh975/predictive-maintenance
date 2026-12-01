/**
 * Page: Model Performance (#/models)
 * Loads metrics.json, feature_importance.json, and model_version.json dynamically.
 */

window.Pages = window.Pages || {};

let modelCharts = [];

window.Pages.models = {
  title: "Model Performance & Calibration",

  cleanup() {
    modelCharts.forEach((c) => c.destroy());
    modelCharts = [];
  },

  async render(root) {
    modelCharts.forEach((c) => c.destroy());
    modelCharts = [];
    root.innerHTML = skeletonGrid(4);

    try {
      const perf = await API.getModelPerformance();
      const metrics = perf.metrics || {};
      const models = metrics.models || {};
      const bestName = metrics.best || "";
      const cal = metrics.calibration || {};
      const modes = metrics.failure_mode_models || {};
      const version = perf.version || {};
      const fi = perf.feature_importance || {};

      const modelNames = Object.keys(models);

      root.innerHTML = `
        <div class="banner banner-info">
          <strong>Deployed Pipeline:</strong> <code>${escapeHtml(bestName)}</code> (v${escapeHtml(version.model_version || metrics.model_version)}) ·
          Trained: ${escapeHtml(metrics.trained_at || "")} · Data Hash: <code>${escapeHtml(version.data_hash || "")}</code><br>
          <span class="small">Selection Criterion: ${escapeHtml(metrics.selection_criterion || "F2 Score")} · ${tooltipBadge("SMOTE", "Synthetic Minority Over-sampling applied strictly inside training CV folds (ratio=0.25); test split (1,995 rows, 3.31% failures) remained untouched.")}</span>
        </div>

        <div class="card" style="margin-bottom:1.25rem">
          <div class="card-header"><h3 class="card-title">4-Model Test Set Comparison (Untouched 20% Split)</h3></div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Model</th>
                  <th>Accuracy</th>
                  <th>Precision</th>
                  <th>Recall</th>
                  <th>F1</th>
                  <th>${tooltipBadge("F2 Score", "Weights Recall twice as heavily as Precision so missed machine failures are penalized strongly.")}</th>
                  <th>ROC-AUC</th>
                  <th>${tooltipBadge("PR-AUC", "Precision-Recall Area Under Curve: informative under severe class imbalance (~3.3% failures).")}</th>
                  <th>CV F2 (Mean ± Std)</th>
                  <th>Best Params</th>
                </tr>
              </thead>
              <tbody>
                ${modelNames
                  .map((n) => {
                    const m = models[n];
                    const params = Object.entries(m.best_params || {})
                      .map(([k, v]) => `${k.replace("clf__", "")}=${v}`)
                      .join(", ");
                    return `
                    <tr class="${n === bestName ? "row-best" : ""}">
                      <td>${escapeHtml(n)} ${n === bestName ? `<span class="chip chip-info">DEPLOYED</span>` : ""}</td>
                      <td>${m.ACC.toFixed(4)}</td>
                      <td>${m.Precision.toFixed(4)}</td>
                      <td>${m.Recall.toFixed(4)}</td>
                      <td>${m.F1.toFixed(4)}</td>
                      <td><strong>${m.F2.toFixed(4)}</strong></td>
                      <td>${m.AUC.toFixed(4)}</td>
                      <td>${m.PR_AUC.toFixed(4)}</td>
                      <td>${m.cv_mean_f2.toFixed(4)} ± ${m.cv_std_f2.toFixed(4)}</td>
                      <td class="small">${escapeHtml(params)}</td>
                    </tr>`;
                  })
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>

        <div class="grid-2" style="margin-bottom:1.25rem">
          <div class="card"><h3 class="card-title">Metrics Comparison</h3><div class="chart-box"><canvas id="mp_bars"></canvas></div></div>
          <div class="card"><h3 class="card-title">Permutation Feature Importance (${escapeHtml(bestName)})</h3><div class="chart-box"><canvas id="mp_fi"></canvas></div></div>
          <div class="card"><h3 class="card-title">ROC Curves (All 4 Models)</h3><div class="chart-box"><canvas id="mp_roc"></canvas></div></div>
          <div class="card"><h3 class="card-title">Precision-Recall Curves (All 4 Models)</h3><div class="chart-box"><canvas id="mp_pr"></canvas></div></div>
        </div>

        <div class="grid-2" style="margin-bottom:1.25rem">
          <div class="card">
            <div class="card-header"><h3 class="card-title">Probability Calibration Curve (Brier: ${cal.brier_raw} &rarr; ${cal.brier_calibrated})</h3></div>
            <p class="small muted" style="margin-top:0">${escapeHtml(cal.note || "")}</p>
            <div class="chart-box-sm"><canvas id="mp_cal"></canvas></div>
          </div>

          <div class="card">
            <div class="card-header"><h3 class="card-title">Confusion Matrices (Test Set, n=${metrics.test_rows})</h3></div>
            <div class="grid-2">
              ${modelNames
                .map((n) => {
                  const cm = models[n].confusion_matrix || [[0, 0], [0, 0]];
                  return `
                  <div style="border:1px solid var(--line);border-radius:8px;padding:0.65rem">
                    <strong>${escapeHtml(n)}</strong>
                    <table style="margin-top:0.35rem;font-size:0.8rem">
                      <tr><th></th><th>Pred 0</th><th>Pred 1</th></tr>
                      <tr><th>True 0</th><td>${cm[0][0]}</td><td>${cm[0][1]}</td></tr>
                      <tr><th>True 1</th><td>${cm[1][0]}</td><td>${cm[1][1]}</td></tr>
                    </table>
                  </div>`;
                })
                .join("")}
            </div>
          </div>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Failure-Mode Classifier Evaluation Status</h3></div>
          <div class="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Code</th>
                  <th>Failure Mode</th>
                  <th>Train / Test Positives</th>
                  <th>Recall</th>
                  <th>PR-AUC</th>
                  <th>F2</th>
                  <th>UI Status</th>
                  <th>Notes</th>
                </tr>
              </thead>
              <tbody>
                ${Object.entries(modes)
                  .map(
                    ([code, info]) => `
                  <tr>
                    <td><strong>${escapeHtml(code)}</strong></td>
                    <td>${escapeHtml(info.name)}</td>
                    <td>${info.train_support} / ${info.test_support}</td>
                    <td>${info.Recall != null ? info.Recall.toFixed(4) : "—"}</td>
                    <td>${info.PR_AUC != null ? info.PR_AUC.toFixed(4) : "—"}</td>
                    <td>${info.F2 != null ? info.F2.toFixed(4) : "—"}</td>
                    <td>${info.reliable ? `<span class="chip chip-ok">RELIABLE</span>` : `<span class="chip chip-warn">WITHHELD</span>`}</td>
                    <td class="small">${escapeHtml(info.reason || "")}</td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        </div>
      `;

      const c = chartColors();
      const scoreKeys = ["ACC", "Precision", "Recall", "F1", "F2", "AUC", "PR_AUC"];
      modelCharts.push(new Chart(document.getElementById("mp_bars"), {
        type: "bar",
        data: {
          labels: scoreKeys,
          datasets: modelNames.map((n, i) => ({
            label: n,
            data: scoreKeys.map((k) => models[n][k]),
            backgroundColor: c.palette[i % c.palette.length],
            borderRadius: 4,
          })),
        },
        options: baseChartOptions({ scales: { y: { min: 0, max: 1 } } }),
      }));

      const bestFi = fi[bestName] || {};
      modelCharts.push(new Chart(document.getElementById("mp_fi"), {
        type: "bar",
        data: {
          labels: Object.keys(bestFi),
          datasets: [{ label: "Normalized Importance (F2)", data: Object.values(bestFi), backgroundColor: c.accent, borderRadius: 4 }],
        },
        options: baseChartOptions({ indexAxis: "y" }),
      }));

      modelCharts.push(new Chart(document.getElementById("mp_roc"), {
        type: "line",
        data: {
          datasets: modelNames.map((n, i) => ({
            label: `${n} (AUC=${models[n].AUC})`,
            data: (models[n].roc_curve?.fpr || []).map((x, idx) => ({ x, y: models[n].roc_curve.tpr[idx] })),
            borderColor: c.palette[i % c.palette.length],
            tension: 0.15,
            pointRadius: 0,
            borderWidth: 2,
          })),
        },
        options: baseChartOptions({
          scales: {
            x: { type: "linear", min: 0, max: 1, title: { display: true, text: "False Positive Rate" } },
            y: { min: 0, max: 1, title: { display: true, text: "True Positive Rate" } },
          },
        }),
      }));

      modelCharts.push(new Chart(document.getElementById("mp_pr"), {
        type: "line",
        data: {
          datasets: modelNames.map((n, i) => ({
            label: `${n} (PR-AUC=${models[n].PR_AUC})`,
            data: (models[n].pr_curve?.recall || []).map((x, idx) => ({ x, y: models[n].pr_curve.precision[idx] })),
            borderColor: c.palette[i % c.palette.length],
            tension: 0.15,
            pointRadius: 0,
            borderWidth: 2,
          })),
        },
        options: baseChartOptions({
          scales: {
            x: { type: "linear", min: 0, max: 1, title: { display: true, text: "Recall" } },
            y: { min: 0, max: 1, title: { display: true, text: "Precision" } },
          },
        }),
      }));

      if (cal.curve_raw && cal.curve_calibrated) {
        modelCharts.push(new Chart(document.getElementById("mp_cal"), {
          type: "line",
          data: {
            datasets: [
              { label: "Perfect Calibration", data: [{ x: 0, y: 0 }, { x: 1, y: 1 }], borderColor: c.muted, borderDash: [5, 5], pointRadius: 0 },
              {
                label: `Raw SMOTE-inflated (Brier=${cal.brier_raw})`,
                data: cal.curve_raw.mean_predicted.map((x, i) => ({ x, y: cal.curve_raw.fraction_positive[i] })),
                borderColor: c.bad,
                borderWidth: 2,
              },
              {
                label: `Calibrated ${cal.method} (Brier=${cal.brier_calibrated})`,
                data: cal.curve_calibrated.mean_predicted.map((x, i) => ({ x, y: cal.curve_calibrated.fraction_positive[i] })),
                borderColor: c.ok,
                borderWidth: 2,
              },
            ],
          },
          options: baseChartOptions({
            scales: {
              x: { type: "linear", min: 0, max: 1, title: { display: true, text: "Mean Predicted Probability" } },
              y: { min: 0, max: 1, title: { display: true, text: "Observed Failure Fraction" } },
            },
          }),
        }));
      }
    } catch (err) {
      root.innerHTML = `<div class="banner banner-bad">Failed to load model performance: ${escapeHtml(err.message)}</div>`;
    }
  },
};

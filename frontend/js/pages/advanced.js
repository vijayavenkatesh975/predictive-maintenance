/**
 * Hidden Page 4: "Advanced" (footer link only)
 * Loads Chart.js dynamically on demand, uses dual labels ("Friendly (Original)"),
 * displays model metrics/ROC/feature importance + CSV Batch Check.
 */

window.Pages = window.Pages || {};

let advCharts = [];

function ensureChartJsLoaded() {
  if (window.Chart) return Promise.resolve();
  return new Promise((resolve, reject) => {
    const s = document.createElement("script");
    s.src = "https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js";
    s.onload = resolve;
    s.onerror = () => reject(new Error("Could not load Chart.js."));
    document.head.appendChild(s);
  });
}

window.Pages.advanced = {
  async render(root) {
    advCharts.forEach((c) => c.destroy());
    advCharts = [];
    root.innerHTML = `<div class="card"><p>Loading technical details...</p></div>`;

    let info;
    let labels;
    let chartLoaded = false;
    try {
      [info, labels] = await Promise.all([API.getModelInfo(), API.getLabels()]);
    } catch (err) {
      root.innerHTML = `<div class="card"><p class="inline-error">${escapeHtml(err.message)}</p></div>`;
      return;
    }

    try {
      await ensureChartJsLoaded();
      chartLoaded = Boolean(window.Chart);
    } catch (_err) {
      chartLoaded = false;
    }

    const metrics = info.metrics || {};
    const version = info.version || {};
    const stats = info.training_stats || {};
    const bestName = metrics.best || version.selected_model || "RFC";
    const models = metrics.models || {};
    const bestM = models[bestName] || {};
    const cm = bestM.confusion_matrix || [[0, 0], [0, 0]];
    const fi = (info.feature_importance || {})[bestName] || {};
    const retrain = metrics.balanced_retrain || null;

    const origToDual = {
      "Type": labels.inputs.type.full,
      "Air temperature": labels.inputs.air_temp.full,
      "Process temperature": labels.inputs.process_temp.full,
      "Rotational speed": labels.inputs.rpm.full,
      "Torque": labels.inputs.torque.full,
      "Tool wear": labels.inputs.tool_wear.full,
    };

    root.innerHTML = `
      <h1>Advanced &amp; Technical Details</h1>
      <p class="lead">Model performance, calibration details, dataset summary, and CSV batch checking.</p>

      <div class="card" style="margin-bottom:1.25rem">
        <h2>Batch Check (Upload CSV)</h2>
        <p class="helper-text" style="margin-top:0">
          Columns: <code>machine_name</code>,
          <code>type</code> (${escapeHtml(labels.inputs.type.full)}),
          <code>air_temp</code> (${escapeHtml(labels.inputs.air_temp.full)}),
          <code>process_temp</code> (${escapeHtml(labels.inputs.process_temp.full)}),
          <code>rpm</code> (${escapeHtml(labels.inputs.rpm.full)}),
          <code>torque</code> (${escapeHtml(labels.inputs.torque.full)}),
          <code>tool_wear</code> (${escapeHtml(labels.inputs.tool_wear.full)}).
        </p>
        <form id="batchForm" class="btn-row" style="margin-bottom:0.85rem">
          <input id="batchFile" type="file" accept=".csv" required style="max-width:320px">
          <button type="submit" class="btn btn-primary btn-sm" id="btnBatchRun">Run Batch Check</button>
          <a href="/api/batch/template.csv" class="btn btn-secondary btn-sm">Download Template CSV</a>
        </form>
        <div id="batchOutput"></div>
      </div>

      <div class="card" style="margin-bottom:1.25rem">
        <h2>Model Summary (${escapeHtml(retrain ? retrain.selected : bestName)} v${escapeHtml(version.model_version || "3.0.0")})</h2>
        <p class="helper-text" style="margin-top:0">
          Dataset: <strong>${escapeHtml(stats.dataset || "UCI AI4I 2020 (Synthetic)")}</strong> —
          ${escapeHtml(stats.cleaned_rows)} cleaned rows (${escapeHtml(stats.train_rows)} train / ${escapeHtml(stats.test_rows)} untouched test,
          ${((stats.test_failure_rate || 0) * 100).toFixed(2)}% failures).
        </p>

        ${
          retrain
            ? `<div class="helper-text" style="margin-bottom:0.75rem;color:var(--ink)">
                <strong>Before vs. After Balanced Retraining + Calibration:</strong>
                SMOTE-RFC calibrated (Precision ${retrain.before_smote_cal.Precision}, Recall ${retrain.before_smote_cal.Recall})
                &rarr; Balanced ${escapeHtml(retrain.selected)} calibrated (${escapeHtml(retrain.calibration_method)}:
                Precision <strong>${retrain.after_balanced_cal.Precision}</strong>,
                Recall <strong>${retrain.after_balanced_cal.Recall}</strong>,
                F2 <strong>${retrain.after_balanced_cal.F2}</strong>,
                Brier <strong>${retrain.brier_calibrated}</strong>).
              </div>`
            : ""
        }

        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Metric</th><th>Score</th><th>Plain Explanation</th></tr>
            </thead>
            <tbody>
              <tr><td><strong>Accuracy</strong></td><td>${((retrain ? retrain.after_balanced_raw.AUC && bestM.ACC : bestM.ACC) * 100).toFixed(1)}%</td><td>How often the model is right overall across all test cycles.</td></tr>
              <tr><td><strong>Precision</strong></td><td>${(((retrain ? retrain.after_balanced_cal.Precision : bestM.Precision) || 0) * 100).toFixed(1)}%</td><td>When it flags a failure, how often it is truly a failure.</td></tr>
              <tr><td><strong>Recall</strong></td><td>${(((retrain ? retrain.after_balanced_cal.Recall : bestM.Recall) || 0) * 100).toFixed(1)}%</td><td>Out of all real failures in the test data, how many it caught.</td></tr>
              <tr><td><strong>F1 Score</strong></td><td>${((retrain ? retrain.after_balanced_cal.F1 : bestM.F1) || 0).toFixed(3)}</td><td>Balance between Precision and Recall.</td></tr>
              <tr><td><strong>F2 Score</strong></td><td>${((retrain ? retrain.after_balanced_cal.F2 : bestM.F2) || 0).toFixed(3)}</td><td>Weights Recall twice as high as Precision so missed faults hurt more.</td></tr>
              <tr><td><strong>ROC-AUC</strong></td><td>${((retrain ? retrain.after_balanced_cal.AUC : bestM.AUC) || 0).toFixed(3)}</td><td>How well the model separates safe cycles from failing ones.</td></tr>
            </tbody>
          </table>
        </div>

        <h3 style="margin-top:1rem">Confusion Matrix (Test Set, n=${escapeHtml(metrics.test_rows)})</h3>
        <div class="table-wrap" style="max-width:420px">
          <table>
            <tr><th></th><th>Predicted Safe (0)</th><th>Predicted Fault (1)</th></tr>
            <tr><th>Actually Safe (0)</th><td>${cm[0][0]}</td><td>${cm[0][1]} (false alarms)</td></tr>
            <tr><th>Actually Fault (1)</th><td>${cm[1][0]} (missed)</td><td>${cm[1][1]} (caught)</td></tr>
          </table>
        </div>
      </div>

      <div class="grid-2">
        <div class="card"><h3>ROC Curve (Evaluated Models)</h3><div class="chart-box"><canvas id="advRoc"></canvas></div></div>
        <div class="card"><h3>Feature Importance</h3><div class="chart-box"><canvas id="advFi"></canvas></div></div>
      </div>
    `;

    document.getElementById("batchForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      const fileIn = document.getElementById("batchFile");
      const outEl = document.getElementById("batchOutput");
      if (!fileIn.files.length) return;

      const fd = new FormData();
      fd.append("file", fileIn.files[0]);

      const btn = document.getElementById("btnBatchRun");
      btn.disabled = true;
      btn.textContent = "Checking...";
      try {
        const res = await API.uploadBatch(fd);
        const s = res.summary;
        const rows = res.rows || [];

        const csvLines = [
          [
            "row",
            "machine_name",
            labels.inputs.type.full,
            labels.inputs.air_temp.full,
            labels.inputs.process_temp.full,
            labels.inputs.rpm.full,
            labels.inputs.torque.full,
            labels.inputs.tool_wear.full,
            "status",
            "risk_percent",
            "main_problem",
            "action",
          ].map((h) => `"${h}"`).join(","),
          ...rows.map((r) =>
            [r.row, r.machine_name, r.type ?? "", r.air_temp ?? "", r.process_temp ?? "", r.rpm ?? "", r.torque ?? "", r.tool_wear ?? "", r.status, r.risk_percent ?? "", r.main_problem, r.action]
              .map((cell) => `"${String(cell ?? "").replace(/"/g, '""')}"`)
              .join(",")
          ),
        ];
        const blob = new Blob([csvLines.join("\n")], { type: "text/csv;charset=utf-8;" });
        const dlUrl = URL.createObjectURL(blob);

        outEl.innerHTML = `
          <div class="btn-row" style="justify-content:space-between;margin:0.65rem 0">
            <div><strong>Checked ${s.total} rows:</strong> ${s.safe} Safe · ${s.watch} Watch · ${s.danger} Danger · ${s.errors} Errors</div>
            <a href="${dlUrl}" download="batch_results.csv" class="btn btn-secondary btn-sm">Download Results CSV</a>
          </div>
          <div class="table-wrap">
            <table>
              <thead><tr><th>#</th><th>Machine</th><th>Status</th><th>Risk</th><th>Main Problem</th><th>What to do</th></tr></thead>
              <tbody>
                ${rows
                  .map(
                    (r) => `
                  <tr>
                    <td>${r.row}</td>
                    <td><strong>${escapeHtml(r.machine_name)}</strong></td>
                    <td>${r.level ? statusBadgeHtml(r.level) : escapeHtml(r.status)}</td>
                    <td>${r.risk_percent != null ? r.risk_percent + "%" : "—"}</td>
                    <td>${escapeHtml(r.main_problem)}</td>
                    <td>${escapeHtml(r.action)}</td>
                  </tr>`
                  )
                  .join("")}
              </tbody>
            </table>
          </div>
        `;
      } catch (err) {
        outEl.innerHTML = `<p class="inline-error">${escapeHtml(err.message)}</p>`;
      } finally {
        btn.disabled = false;
        btn.textContent = "Run Batch Check";
      }
    });

    if (!chartLoaded) {
      document.getElementById("advRoc").parentElement.innerHTML = '<p class="helper-text">Charts require internet access to load Chart.js.</p>';
      document.getElementById("advFi").parentElement.innerHTML = '<p class="helper-text">Charts require internet access to load Chart.js.</p>';
      return;
    }

    const isDark = document.documentElement.getAttribute("data-theme") === "dark";
    const tickColor = isDark ? "#CBD5E1" : "#475569";
    const gridColor = isDark ? "rgba(255,255,255,0.08)" : "rgba(15,23,42,0.08)";
    const palette = ["#2563EB", "#16A34A", "#D97706", "#DC2626"];

    advCharts.push(
      new Chart(document.getElementById("advRoc"), {
        type: "line",
        data: {
          datasets: Object.keys(models).map((name, i) => ({
            label: `${name} (AUC=${models[name].AUC})`,
            data: (models[name].roc_curve?.fpr || []).map((x, idx) => ({ x, y: models[name].roc_curve.tpr[idx] })),
            borderColor: palette[i % palette.length],
            borderWidth: 2,
            pointRadius: 0,
            tension: 0.15,
          })),
        },
        options: {
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { labels: { color: tickColor } } },
          scales: {
            x: { type: "linear", min: 0, max: 1, ticks: { color: tickColor }, grid: { color: gridColor } },
            y: { min: 0, max: 1, ticks: { color: tickColor }, grid: { color: gridColor } },
          },
        },
      })
    );

    advCharts.push(
      new Chart(document.getElementById("advFi"), {
        type: "bar",
        data: {
          labels: Object.keys(fi).map((k) => origToDual[k] || k),
          datasets: [{ label: "Importance", data: Object.values(fi), backgroundColor: "#2563EB", borderRadius: 4 }],
        },
        options: {
          indexAxis: "y",
          responsive: true,
          maintainAspectRatio: false,
          plugins: { legend: { display: false } },
          scales: {
            x: { ticks: { color: tickColor }, grid: { color: gridColor } },
            y: { ticks: { color: tickColor }, grid: { color: gridColor } },
          },
        },
      })
    );
  },
};

/**
 * Page: Overview (#/overview)
 * Displays dynamic SQLite summary cards, computed analytical insights, and key fleet snapshots.
 */

window.Pages = window.Pages || {};

let overviewCharts = [];

window.Pages.overview = {
  title: "System Overview",

  cleanup() {
    overviewCharts.forEach((c) => c.destroy());
    overviewCharts = [];
  },

  async render(root) {
    overviewCharts.forEach((c) => c.destroy());
    overviewCharts = [];
    root.innerHTML = skeletonGrid(4);

    try {
      const [data, alertsResp] = await Promise.all([
        API.getAnalytics(),
        API.listAlerts({ status: "open" }),
      ]);
      const s = data.summary;
      const charts = data.charts;
      const insights = data.insights || [];
      const openAlerts = (alertsResp.alerts || []).slice(0, 5);

      root.innerHTML = `
        <div class="banner banner-info">
          <strong>System Overview:</strong> All counts, charts, and insights below are dynamically calculated from
          SQLite telemetry records and trained model outputs on the synthetic <strong>UCI AI4I 2020</strong> dataset.
          <div class="btn-row" style="margin-top:0.6rem">
            <a href="#/predict" class="btn btn-primary btn-sm">Run Manual Prediction</a>
            <a href="#/live" class="btn btn-secondary btn-sm">Open Live Simulator</a>
          </div>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card"><div class="kpi-label">Total Machines</div><div class="kpi-num" id="ov_m">0</div></div>
          <div class="kpi-card"><div class="kpi-label">Sensor Readings</div><div class="kpi-num" id="ov_r">0</div></div>
          <div class="kpi-card"><div class="kpi-label">Total Predictions</div><div class="kpi-num" id="ov_p">0</div></div>
          <div class="kpi-card"><div class="kpi-label">Healthy Machines</div><div class="kpi-num" style="color:var(--ok)" id="ov_h">0</div></div>
          <div class="kpi-card"><div class="kpi-label">Warning Machines</div><div class="kpi-num" style="color:var(--warn)" id="ov_w">0</div></div>
          <div class="kpi-card"><div class="kpi-label">Critical Machines</div><div class="kpi-num" style="color:var(--bad)" id="ov_c">0</div></div>
          <div class="kpi-card"><div class="kpi-label">Predicted Failures</div><div class="kpi-num" id="ov_f">0</div></div>
          <div class="kpi-card"><div class="kpi-label">Avg Failure Prob.</div><div class="kpi-num" id="ov_avg">0%</div></div>
        </div>

        <div class="grid-2" style="margin-bottom:1.25rem">
          <div class="card">
            <div class="card-header"><h3 class="card-title">Machine Health Distribution</h3></div>
            <div class="chart-box-sm"><canvas id="ovHealthChart"></canvas></div>
          </div>
          <div class="card">
            <div class="card-header"><h3 class="card-title">Machine-Wise Failure Risk (%)</h3></div>
            <div class="chart-box-sm"><canvas id="ovRiskChart"></canvas></div>
          </div>
        </div>

        <div class="grid-2">
          <div class="card">
            <div class="card-header"><h3 class="card-title">Calculated Analytical Insights</h3></div>
            <ul style="padding-left:1.2rem;margin:0">
              ${insights.map((ins) => `<li style="margin-bottom:0.45rem">${escapeHtml(ins.text)}</li>`).join("")}
            </ul>
          </div>

          <div class="card">
            <div class="card-header">
              <h3 class="card-title">Recent Open Alerts</h3>
              <a href="#/alerts" class="btn btn-secondary btn-sm">Manage Alerts</a>
            </div>
            ${
              openAlerts.length === 0
                ? `<p class="muted">No open alerts right now.</p>`
                : `<ul style="list-style:none;padding:0;margin:0;display:grid;gap:0.55rem">
                    ${openAlerts
                      .map(
                        (a) => `
                      <li style="padding:0.55rem 0.75rem;border:1px solid var(--line);border-radius:8px">
                        <div style="display:flex;justify-content:space-between;align-items:center">
                          <strong>${escapeHtml(a.machine_id)}</strong>
                          ${statusChip(a.severity)}
                        </div>
                        <div class="small muted">${escapeHtml(a.created_at)}</div>
                        <div class="small">${escapeHtml(a.message)}</div>
                      </li>`
                      )
                      .join("")}
                  </ul>`
            }
          </div>
        </div>
      `;

      animateCountUp(document.getElementById("ov_m"), s.total_machines);
      animateCountUp(document.getElementById("ov_r"), s.total_readings);
      animateCountUp(document.getElementById("ov_p"), s.total_predictions);
      animateCountUp(document.getElementById("ov_h"), s.healthy_machines);
      animateCountUp(document.getElementById("ov_w"), s.warning_machines);
      animateCountUp(document.getElementById("ov_c"), s.critical_machines);
      animateCountUp(document.getElementById("ov_f"), s.total_predicted_failures);
      animateCountUp(document.getElementById("ov_avg"), s.avg_probability_pct, "%", 1);

      const c = chartColors();
      const ch1 = document.getElementById("ovHealthChart");
      if (ch1) {
        overviewCharts.push(
          new Chart(ch1, {
            type: "doughnut",
            data: {
              labels: charts.health_distribution.labels,
              datasets: [{
                data: charts.health_distribution.values,
                backgroundColor: [c.ok, c.warn, c.bad],
              }],
            },
            options: baseChartOptions({ scales: false }),
          })
        );
      }

      const ch2 = document.getElementById("ovRiskChart");
      if (ch2) {
        const statuses = charts.machine_wise_risk.statuses || [];
        overviewCharts.push(
          new Chart(ch2, {
            type: "bar",
            data: {
              labels: charts.machine_wise_risk.labels,
              datasets: [{
                label: "Calibrated Risk (%)",
                data: charts.machine_wise_risk.values,
                backgroundColor: statuses.map((st) => (st === "CRITICAL" ? c.bad : st === "WARNING" ? c.warn : c.ok)),
                borderRadius: 6,
              }],
            },
            options: baseChartOptions({ scales: { y: { min: 0, max: 100 } } }),
          })
        );
      }
    } catch (err) {
      root.innerHTML = `<div class="banner banner-bad">Failed to load overview: ${escapeHtml(err.message)}</div>`;
    }
  },
};

/**
 * Page: Dynamic Analytics (#/analytics)
 * Renders all 8 summary cards, 10 dynamic SQLite charts, and computed insight statements.
 */

window.Pages = window.Pages || {};

let analyticsCharts = [];

window.Pages.analytics = {
  title: "Dynamic Analytics",

  cleanup() {
    analyticsCharts.forEach((c) => c.destroy());
    analyticsCharts = [];
  },

  async render(root) {
    analyticsCharts.forEach((c) => c.destroy());
    analyticsCharts = [];
    root.innerHTML = skeletonGrid(4);

    try {
      const data = await API.getAnalytics();
      const s = data.summary;
      const ch = data.charts;
      const insights = data.insights || [];

      root.innerHTML = `
        <div class="banner banner-info">
          <strong>Live Database Analytics:</strong> ${escapeHtml(data.dataset_note)}
          <button id="btnRefreshAnalytics" class="btn btn-secondary btn-sm" style="margin-left:0.75rem">Refresh</button>
        </div>

        <div class="kpi-grid">
          <div class="kpi-card"><div class="kpi-label">Total Machines</div><div class="kpi-num">${s.total_machines}</div></div>
          <div class="kpi-card"><div class="kpi-label">Total Sensor Readings</div><div class="kpi-num">${s.total_readings}</div></div>
          <div class="kpi-card"><div class="kpi-label">Total Predictions</div><div class="kpi-num">${s.total_predictions}</div></div>
          <div class="kpi-card"><div class="kpi-label">Healthy Machines</div><div class="kpi-num" style="color:var(--ok)">${s.healthy_machines}</div></div>
          <div class="kpi-card"><div class="kpi-label">Warning Machines</div><div class="kpi-num" style="color:var(--warn)">${s.warning_machines}</div></div>
          <div class="kpi-card"><div class="kpi-label">Critical Machines</div><div class="kpi-num" style="color:var(--bad)">${s.critical_machines}</div></div>
          <div class="kpi-card"><div class="kpi-label">Predicted Failure Cases</div><div class="kpi-num">${s.total_predicted_failures}</div></div>
          <div class="kpi-card"><div class="kpi-label">Avg Predicted Prob.</div><div class="kpi-num">${s.avg_probability_pct}%</div></div>
        </div>

        <div class="card" style="margin-bottom:1.25rem">
          <div class="card-header"><h3 class="card-title">Dynamic Analytical Insights</h3></div>
          <ul style="padding-left:1.2rem;margin:0">
            ${insights.map((i) => `<li style="margin-bottom:0.4rem">${escapeHtml(i.text)}</li>`).join("")}
          </ul>
        </div>

        <div class="grid-2">
          <div class="card"><h3 class="card-title">1. Machine Health Distribution</h3><div class="chart-box-sm"><canvas id="an_1"></canvas></div></div>
          <div class="card"><h3 class="card-title">2. Failure vs Non-Failure Predictions</h3><div class="chart-box-sm"><canvas id="an_2"></canvas></div></div>
          <div class="card"><h3 class="card-title">3. Failure Probability Distribution</h3><div class="chart-box-sm"><canvas id="an_3"></canvas></div></div>
          <div class="card"><h3 class="card-title">4. Sensor Temperature Trends (K)</h3><div class="chart-box-sm"><canvas id="an_4"></canvas></div></div>
          <div class="card"><h3 class="card-title">5. Torque Trends (Nm)</h3><div class="chart-box-sm"><canvas id="an_5"></canvas></div></div>
          <div class="card"><h3 class="card-title">6. Rotational Speed Trends (RPM)</h3><div class="chart-box-sm"><canvas id="an_6"></canvas></div></div>
          <div class="card"><h3 class="card-title">7. Tool Wear Distribution</h3><div class="chart-box-sm"><canvas id="an_7"></canvas></div></div>
          <div class="card"><h3 class="card-title">8. Machine-wise Risk Comparison (%)</h3><div class="chart-box-sm"><canvas id="an_8"></canvas></div></div>
          <div class="card"><h3 class="card-title">9. Daily Prediction Activity</h3><div class="chart-box-sm"><canvas id="an_9"></canvas></div></div>
          <div class="card">
            <h3 class="card-title">10. Failure Mode Distribution (Reliable Modes)</h3>
            <p class="small muted" style="margin:0.2rem 0 0.5rem">${escapeHtml(ch.failure_mode_distribution.note || "")}</p>
            <div class="chart-box-sm"><canvas id="an_10"></canvas></div>
          </div>
        </div>
      `;

      document.getElementById("btnRefreshAnalytics")?.addEventListener("click", () => this.render(root));

      const c = chartColors();

      // 1. Health Distribution
      analyticsCharts.push(new Chart(document.getElementById("an_1"), {
        type: "doughnut",
        data: { labels: ch.health_distribution.labels, datasets: [{ data: ch.health_distribution.values, backgroundColor: [c.ok, c.warn, c.bad] }] },
        options: baseChartOptions({ scales: false }),
      }));

      // 2. Failure vs Non-Failure
      analyticsCharts.push(new Chart(document.getElementById("an_2"), {
        type: "doughnut",
        data: { labels: ch.failure_vs_non_failure.labels, datasets: [{ data: ch.failure_vs_non_failure.values, backgroundColor: [c.accent, c.bad] }] },
        options: baseChartOptions({ scales: false }),
      }));

      // 3. Probability Distribution
      analyticsCharts.push(new Chart(document.getElementById("an_3"), {
        type: "bar",
        data: { labels: ch.probability_distribution.labels, datasets: [{ label: "Predictions", data: ch.probability_distribution.values, backgroundColor: c.accent, borderRadius: 4 }] },
        options: baseChartOptions(),
      }));

      // 4. Temperature Trends
      const ctx4 = document.getElementById("an_4").getContext("2d");
      analyticsCharts.push(new Chart(ctx4, {
        type: "line",
        data: {
          labels: ch.temperature_trends.labels,
          datasets: [
            { label: "Air Temp (K)", data: ch.temperature_trends.air_temp, borderColor: c.accent, tension: 0.25, pointRadius: 1.5 },
            { label: "Process Temp (K)", data: ch.temperature_trends.process_temp, borderColor: c.warn, tension: 0.25, pointRadius: 1.5 },
          ],
        },
        options: baseChartOptions({ scales: { x: { display: false } } }),
      }));

      // 5. Torque Trends
      const ctx5 = document.getElementById("an_5").getContext("2d");
      analyticsCharts.push(new Chart(ctx5, {
        type: "line",
        data: {
          labels: ch.torque_trends.labels,
          datasets: [{ label: "Torque (Nm)", data: ch.torque_trends.torque, borderColor: "#7C3AED", backgroundColor: makeAreaGradient(ctx5, "#7C3AED"), fill: true, tension: 0.25, pointRadius: 1.5 }],
        },
        options: baseChartOptions({ scales: { x: { display: false } } }),
      }));

      // 6. Speed Trends
      const ctx6 = document.getElementById("an_6").getContext("2d");
      analyticsCharts.push(new Chart(ctx6, {
        type: "line",
        data: {
          labels: ch.speed_trends.labels,
          datasets: [{ label: "Speed (RPM)", data: ch.speed_trends.rotational_speed, borderColor: c.ok, backgroundColor: makeAreaGradient(ctx6, c.ok), fill: true, tension: 0.25, pointRadius: 1.5 }],
        },
        options: baseChartOptions({ scales: { x: { display: false } } }),
      }));

      // 7. Tool Wear Distribution
      analyticsCharts.push(new Chart(document.getElementById("an_7"), {
        type: "bar",
        data: { labels: ch.tool_wear_distribution.labels, datasets: [{ label: "Readings", data: ch.tool_wear_distribution.values, backgroundColor: "#0891B2", borderRadius: 4 }] },
        options: baseChartOptions(),
      }));

      // 8. Machine-wise Risk Comparison
      const stList = ch.machine_wise_risk.statuses || [];
      analyticsCharts.push(new Chart(document.getElementById("an_8"), {
        type: "bar",
        data: {
          labels: ch.machine_wise_risk.labels,
          datasets: [{ label: "Latest Risk (%)", data: ch.machine_wise_risk.values, backgroundColor: stList.map((st) => (st === "CRITICAL" ? c.bad : st === "WARNING" ? c.warn : c.ok)), borderRadius: 5 }],
        },
        options: baseChartOptions({ scales: { y: { min: 0, max: 100 } } }),
      }));

      // 9. Daily Activity
      analyticsCharts.push(new Chart(document.getElementById("an_9"), {
        type: "bar",
        data: {
          labels: ch.daily_activity.labels,
          datasets: [
            { label: "Total Predictions", data: ch.daily_activity.total, backgroundColor: c.accent, borderRadius: 4 },
            { label: "Predicted Failures", data: ch.daily_activity.failures, backgroundColor: c.bad, borderRadius: 4 },
          ],
        },
        options: baseChartOptions(),
      }));

      // 10. Failure Mode Distribution
      if (ch.failure_mode_distribution.available) {
        analyticsCharts.push(new Chart(document.getElementById("an_10"), {
          type: "bar",
          data: {
            labels: ch.failure_mode_distribution.labels,
            datasets: [{ label: "Avg Mode Probability (%)", data: ch.failure_mode_distribution.avg_prob_pct, backgroundColor: [c.warn, c.bad, "#7C3AED"], borderRadius: 5 }],
          },
          options: baseChartOptions({ scales: { y: { min: 0, max: 100 } } }),
        }));
      }
    } catch (err) {
      root.innerHTML = `<div class="banner banner-bad">Failed to load analytics: ${escapeHtml(err.message)}</div>`;
    }
  },
};

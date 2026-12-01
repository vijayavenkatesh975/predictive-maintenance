/**
 * Page: Prediction History (#/history)
 * Filterable log of all SQLite predictions with ability to reopen any record in the full Result View.
 */

window.Pages = window.Pages || {};

window.Pages.history = {
  title: "Prediction History",

  async render(root) {
    root.innerHTML = `
      <div class="card" style="margin-bottom:1.15rem">
        <div class="btn-row">
          <div class="form-field">
            <label for="h_mid">Machine ID</label>
            <input id="h_mid" type="text" placeholder="Filter by Machine ID">
          </div>
          <div class="form-field">
            <label for="h_status">Health Status</label>
            <select id="h_status">
              <option value="">All</option>
              <option value="HEALTHY">HEALTHY</option>
              <option value="WARNING">WARNING</option>
              <option value="CRITICAL">CRITICAL</option>
            </select>
          </div>
          <div class="form-field">
            <label for="h_src">Source</label>
            <select id="h_src">
              <option value="">All</option>
              <option value="manual">Manual UI</option>
              <option value="simulated">Simulated</option>
              <option value="sensor_api">Sensor API</option>
            </select>
          </div>
          <button id="h_filter_btn" class="btn btn-primary btn-sm" style="align-self:flex-end">Filter</button>
        </div>
      </div>

      <div id="historyDetailBox" style="margin-bottom:1.15rem"></div>
      <div id="historyTableCard" class="card"></div>
    `;

    const midEl = document.getElementById("h_mid");
    const statusEl = document.getElementById("h_status");
    const srcEl = document.getElementById("h_src");
    const tableCard = document.getElementById("historyTableCard");
    const detailBox = document.getElementById("historyDetailBox");

    async function loadHistory() {
      const params = {};
      if (midEl.value.trim()) params.machine_id = midEl.value.trim();
      if (statusEl.value) params.status = statusEl.value;
      if (srcEl.value) params.source = srcEl.value;

      const res = await API.listHistory(params);
      const rows = res.history || [];

      if (rows.length === 0) {
        tableCard.innerHTML = `<p class="muted">No prediction history records found.</p>`;
        return;
      }

      tableCard.innerHTML = `
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>ID</th>
                <th>Timestamp</th>
                <th>Machine</th>
                <th>Type</th>
                <th>Air / Proc (K)</th>
                <th>Speed / Torque / Wear</th>
                <th>Calibrated Prob.</th>
                <th>Health</th>
                <th>Quality</th>
                <th>Source</th>
                <th>Inspect</th>
              </tr>
            </thead>
            <tbody>
              ${rows
                .map(
                  (r) => `
                <tr>
                  <td>#${r.prediction_id}</td>
                  <td class="small">${escapeHtml(r.created_at)}</td>
                  <td><strong>${escapeHtml(r.machine_id)}</strong></td>
                  <td>${escapeHtml(r.type)}</td>
                  <td>${r.air_temp.toFixed(1)} / ${r.process_temp.toFixed(1)}</td>
                  <td class="small">${Math.round(r.rotational_speed)} rpm · ${r.torque.toFixed(1)} Nm · ${r.tool_wear.toFixed(0)}m</td>
                  <td><strong>${(r.calibrated_prob * 100).toFixed(1)}%</strong></td>
                  <td>${statusChip(r.health_status)}</td>
                  <td>${statusChip(r.data_quality_status)}</td>
                  <td>${r.is_simulated ? `<span class="chip chip-warn">SIMULATED</span>` : `<span class="chip chip-info">${escapeHtml(r.source)}</span>`}</td>
                  <td><button class="btn btn-secondary btn-sm btn-open-hist" data-id="${r.prediction_id}">Open</button></td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      `;

      tableCard.querySelectorAll(".btn-open-hist").forEach((b) =>
        b.addEventListener("click", async () => {
          const item = await API.getHistoryItem(b.dataset.id);
          renderPredictionResultView(detailBox, item);
          detailBox.scrollIntoView({ behavior: "smooth" });
        })
      );
    }

    document.getElementById("h_filter_btn").addEventListener("click", loadHistory);
    await loadHistory();
  },
};

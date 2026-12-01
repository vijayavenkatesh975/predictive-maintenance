/**
 * Page: Alerts & Notifications (#/alerts)
 * Filter by severity/status, acknowledge, and resolve de-duplicated alerts.
 */

window.Pages = window.Pages || {};

window.Pages.alerts = {
  title: "Alerts & Notifications",

  async render(root) {
    root.innerHTML = `
      <div class="card" style="margin-bottom:1.15rem">
        <div class="btn-row">
          <div class="form-field" style="min-width:170px">
            <label for="alSev">Severity</label>
            <select id="alSev">
              <option value="">All Severities</option>
              <option value="CRITICAL">CRITICAL</option>
              <option value="WARNING">WARNING</option>
            </select>
          </div>
          <div class="form-field" style="min-width:170px">
            <label for="alStat">Status</label>
            <select id="alStat">
              <option value="">All Statuses</option>
              <option value="open" selected>Open</option>
              <option value="acknowledged">Acknowledged</option>
              <option value="resolved">Resolved</option>
            </select>
          </div>
          <button id="alFilterBtn" class="btn btn-primary btn-sm" style="align-self:flex-end">Apply Filters</button>
        </div>
      </div>

      <div id="alertsTableCard" class="card"></div>
    `;

    const sevEl = document.getElementById("alSev");
    const statEl = document.getElementById("alStat");
    const tableCard = document.getElementById("alertsTableCard");

    async function loadAlerts() {
      const params = {};
      if (sevEl.value) params.severity = sevEl.value;
      if (statEl.value) params.status = statEl.value;

      const res = await API.listAlerts(params);
      const alerts = res.alerts || [];

      if (alerts.length === 0) {
        tableCard.innerHTML = `<p class="muted">No alerts matching current filters.</p>`;
        return;
      }

      tableCard.innerHTML = `
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Time</th>
                <th>Machine</th>
                <th>Severity</th>
                <th>Condition &amp; Message</th>
                <th>Prob.</th>
                <th>Recommended Action</th>
                <th>Status</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${alerts
                .map(
                  (a) => `
                <tr>
                  <td class="small">${escapeHtml(a.created_at)}</td>
                  <td><a href="#/machine/${encodeURIComponent(a.machine_id)}"><strong>${escapeHtml(a.machine_id)}</strong></a></td>
                  <td>${statusChip(a.severity)}</td>
                  <td>
                    <div class="small"><strong>${escapeHtml(a.condition)}</strong></div>
                    <div class="small muted">${escapeHtml(a.message)}</div>
                  </td>
                  <td>${a.probability != null ? (a.probability * 100).toFixed(1) + "%" : "—"}</td>
                  <td class="small">${escapeHtml(a.recommended_action || "")}</td>
                  <td>${statusChip(a.status)}</td>
                  <td>
                    <div class="btn-row">
                      ${a.status === "open" ? `<button class="btn btn-warn btn-sm btn-ack" data-id="${a.id}">Acknowledge</button>` : ""}
                      ${a.status !== "resolved" ? `<button class="btn btn-ok btn-sm btn-res" data-id="${a.id}">Resolve</button>` : ""}
                    </div>
                  </td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      `;

      tableCard.querySelectorAll(".btn-ack").forEach((b) =>
        b.addEventListener("click", async () => {
          await API.ackAlert(b.dataset.id);
          showToast("Alert acknowledged", "warn");
          loadAlerts();
        })
      );
      tableCard.querySelectorAll(".btn-res").forEach((b) =>
        b.addEventListener("click", async () => {
          await API.resolveAlert(b.dataset.id);
          showToast("Alert resolved", "ok");
          loadAlerts();
        })
      );
    }

    document.getElementById("alFilterBtn").addEventListener("click", loadAlerts);
    await loadAlerts();
  },
};

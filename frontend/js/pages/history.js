/**
 * Page 2: "History"
 * Past saved machine checks with search, status filter, detail modal/card, CSV download, and clear confirmation.
 */

window.Pages = window.Pages || {};

window.Pages.history = {
  async render(root) {
    root.innerHTML = `
      <h1>History</h1>
      <p class="lead">View past machine checks you saved, search by name, or download your records.</p>

      <div class="card" style="margin-bottom:1.15rem">
        <div class="btn-row" style="justify-content:space-between">
          <div class="btn-row" style="flex:1;min-width:240px">
            <input id="hSearch" type="text" placeholder="Search by machine name or problem..." style="max-width:300px" aria-label="Search past checks">
            <select id="hFilter" style="max-width:170px" aria-label="Filter by status">
              <option value="">All statuses</option>
              <option value="safe">Safe only</option>
              <option value="watch">Watch only</option>
              <option value="danger">Danger only</option>
            </select>
          </div>
          <div class="btn-row">
            <a href="/api/checks/export.csv" class="btn btn-secondary btn-sm">Download as CSV</a>
            <button id="btnClearHist" type="button" class="btn btn-danger btn-sm">Clear history</button>
          </div>
        </div>
      </div>

      <div id="histDetailWrap" style="margin-bottom:1.15rem"></div>
      <div id="histTableWrap" class="card"><p>Loading saved checks...</p></div>
    `;

    const searchEl = document.getElementById("hSearch");
    const filterEl = document.getElementById("hFilter");
    const tableWrap = document.getElementById("histTableWrap");
    const detailWrap = document.getElementById("histDetailWrap");

    async function loadRows() {
      const params = {};
      if (searchEl.value.trim()) params.q = searchEl.value.trim();
      if (filterEl.value) params.level = filterEl.value;

      const data = await API.listChecks(params);
      const rows = data.checks || [];

      if (rows.length === 0) {
        tableWrap.innerHTML = `
          <div style="text-align:center;padding:2rem 1rem">
            <p style="font-size:1.1rem;font-weight:600;margin-bottom:0.75rem">No checks yet. Go to Check a Machine.</p>
            <a href="#/check" class="btn btn-primary">Go to Check a Machine</a>
          </div>
        `;
        return;
      }

      tableWrap.innerHTML = `
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Date</th>
                <th>Machine Name</th>
                <th>Status</th>
                <th>Risk</th>
                <th>Main Problem</th>
              </tr>
            </thead>
            <tbody>
              ${rows
                .map(
                  (r) => `
                <tr class="clickable-row" data-id="${r.id}" tabindex="0" aria-label="Open check for ${escapeHtml(r.machine_name)}">
                  <td>${escapeHtml(r.created_at)}</td>
                  <td><strong>${escapeHtml(r.machine_name)}</strong></td>
                  <td>${statusBadgeHtml(r.level)}</td>
                  <td><strong>${r.risk_percent}%</strong></td>
                  <td>${escapeHtml(r.main_problem)}</td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      `;

      tableWrap.querySelectorAll("tr.clickable-row").forEach((tr) => {
        const openRow = async () => {
          const item = await API.getCheck(tr.dataset.id);
          detailWrap.innerHTML = `
            <div class="card">
              <div class="btn-row" style="justify-content:space-between;margin-bottom:0.75rem">
                <strong>Saved Check — ${escapeHtml(item.inputs.machine_name)} (${escapeHtml(item.created_at)})</strong>
                <button type="button" class="btn btn-secondary btn-sm" id="btnCloseDetail">Close</button>
              </div>
              <div id="histDetailResult"></div>
            </div>
          `;
          renderPlainResultCard(document.getElementById("histDetailResult"), item, { showSaveButton: false });
          document.getElementById("btnCloseDetail")?.addEventListener("click", () => {
            detailWrap.innerHTML = "";
          });
          detailWrap.scrollIntoView({ behavior: "smooth" });
        };
        tr.addEventListener("click", openRow);
        tr.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            openRow();
          }
        });
      });
    }

    let searchTimer = null;
    searchEl.addEventListener("input", () => {
      clearTimeout(searchTimer);
      searchTimer = setTimeout(loadRows, 250);
    });
    filterEl.addEventListener("change", loadRows);

    document.getElementById("btnClearHist").addEventListener("click", async () => {
      if (!window.confirm("Are you sure you want to delete all saved machine checks? This cannot be undone.")) {
        return;
      }
      await API.clearChecks();
      detailWrap.innerHTML = "";
      showToast("History cleared");
      loadRows();
    });

    await loadRows();
  },
};

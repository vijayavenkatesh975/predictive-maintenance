/**
 * Page: Machine Management & Comparison (#/machines)
 * Add/Edit machines, log maintenance, and compare 2+ machines side-by-side.
 */

window.Pages = window.Pages || {};

let compareChart = null;

window.Pages.machines = {
  title: "Machine Management & Comparison",

  cleanup() {
    if (compareChart) {
      compareChart.destroy();
      compareChart = null;
    }
  },

  async render(root) {
    if (compareChart) {
      compareChart.destroy();
      compareChart = null;
    }
    root.innerHTML = skeletonGrid(3);

    const data = await API.listMachines();
    const machines = data.machines || [];

    root.innerHTML = `
      <div class="grid-2" style="margin-bottom:1.25rem">
        <div class="card">
          <div class="card-header"><h3 class="card-title">Add / Edit Machine</h3></div>
          <form id="machineForm" class="form-grid">
            <div class="grid-2">
              <div class="form-field">
                <label for="m_id">Machine ID</label>
                <input id="m_id" type="text" placeholder="e.g. CNC-10" required>
              </div>
              <div class="form-field">
                <label for="m_name">Machine Name</label>
                <input id="m_name" type="text" placeholder="e.g. Vertical Mill #10" required>
              </div>
            </div>
            <div class="grid-2">
              <div class="form-field">
                <label for="m_type">Product Variant (Type)</label>
                <select id="m_type">
                  <option value="L">L</option>
                  <option value="M" selected>M</option>
                  <option value="H">H</option>
                </select>
              </div>
              <div class="form-field">
                <label for="m_loc">Location</label>
                <input id="m_loc" type="text" value="Shop Floor">
              </div>
            </div>
            <div class="grid-2">
              <div class="form-field">
                <label for="m_prof">Simulator Profile</label>
                <select id="m_prof">
                  <option value="healthy">healthy</option>
                  <option value="wearing_tool">wearing_tool</option>
                  <option value="overloaded">overloaded</option>
                  <option value="overheating">overheating</option>
                </select>
              </div>
              <div class="form-field">
                <label for="m_sim">Source Mode</label>
                <select id="m_sim">
                  <option value="0">External / Manual</option>
                  <option value="1">Simulated Fleet</option>
                </select>
              </div>
            </div>
            <div class="btn-row">
              <button type="submit" class="btn btn-primary btn-sm">Add Machine</button>
              <button type="button" id="btnUpdateMachine" class="btn btn-secondary btn-sm">Update Existing</button>
            </div>
          </form>
        </div>

        <div class="card">
          <div class="card-header"><h3 class="card-title">Compare 2+ Machines</h3></div>
          <p class="small muted">Select two or more machines below to compare latest sensors, probabilities, warning/critical counts, and trends.</p>
          <div id="compareCheckboxes" style="display:flex;flex-wrap:wrap;gap:0.65rem;margin-bottom:0.85rem">
            ${machines
              .map(
                (m, i) => `
              <label style="display:inline-flex;align-items:center;gap:0.35rem;font-size:0.86rem;cursor:pointer">
                <input type="checkbox" class="cmp-cb" value="${escapeHtml(m.machine_id)}" ${i < 2 ? "checked" : ""}>
                ${escapeHtml(m.machine_id)}
              </label>`
              )
              .join("")}
          </div>
          <button id="btnCompare" type="button" class="btn btn-primary btn-sm">Compare Selected Machines</button>
        </div>
      </div>

      <div id="compareOutput" style="margin-bottom:1.25rem"></div>

      <div class="card">
        <div class="card-header"><h3 class="card-title">Registered Machines (${machines.length})</h3></div>
        <div class="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Machine ID</th>
                <th>Name</th>
                <th>Type</th>
                <th>Location</th>
                <th>Profile</th>
                <th>Latest Prob.</th>
                <th>Health</th>
                <th>Open Alerts</th>
                <th>Actions</th>
              </tr>
            </thead>
            <tbody>
              ${machines
                .map(
                  (m) => `
                <tr>
                  <td><a href="#/machine/${encodeURIComponent(m.machine_id)}"><strong>${escapeHtml(m.machine_id)}</strong></a></td>
                  <td>${escapeHtml(m.name)}</td>
                  <td>${escapeHtml(m.type)}</td>
                  <td>${escapeHtml(m.location)}</td>
                  <td>${escapeHtml(m.profile)}</td>
                  <td>${m.calibrated_prob != null ? (m.calibrated_prob * 100).toFixed(1) + "%" : "—"}</td>
                  <td>${m.health_status ? statusChip(m.health_status) : "—"}</td>
                  <td>${m.open_alerts || 0}</td>
                  <td>
                    <button class="btn btn-secondary btn-sm btn-fill-edit" data-mid="${escapeHtml(m.machine_id)}"
                      data-name="${escapeHtml(m.name)}" data-type="${escapeHtml(m.type)}"
                      data-loc="${escapeHtml(m.location)}" data-prof="${escapeHtml(m.profile)}">Edit</button>
                  </td>
                </tr>`
                )
                .join("")}
            </tbody>
          </table>
        </div>
      </div>
    `;

    document.querySelectorAll(".btn-fill-edit").forEach((b) => {
      b.addEventListener("click", () => {
        document.getElementById("m_id").value = b.dataset.mid;
        document.getElementById("m_name").value = b.dataset.name;
        document.getElementById("m_type").value = b.dataset.type;
        document.getElementById("m_loc").value = b.dataset.loc;
        document.getElementById("m_prof").value = b.dataset.prof;
      });
    });

    document.getElementById("machineForm").addEventListener("submit", async (e) => {
      e.preventDefault();
      try {
        await API.createMachine({
          machine_id: document.getElementById("m_id").value.trim(),
          name: document.getElementById("m_name").value.trim(),
          type: document.getElementById("m_type").value,
          location: document.getElementById("m_loc").value.trim(),
          profile: document.getElementById("m_prof").value,
          is_simulated: document.getElementById("m_sim").value === "1",
        });
        showToast("Machine registered", "ok");
        this.render(root);
      } catch (err) {
        showToast(err.message, "bad");
      }
    });

    document.getElementById("btnUpdateMachine").addEventListener("click", async () => {
      const mid = document.getElementById("m_id").value.trim();
      if (!mid) return showToast("Enter Machine ID to update", "warn");
      try {
        await API.updateMachine(mid, {
          name: document.getElementById("m_name").value.trim(),
          type: document.getElementById("m_type").value,
          location: document.getElementById("m_loc").value.trim(),
          profile: document.getElementById("m_prof").value,
        });
        showToast(`Updated ${mid}`, "ok");
        this.render(root);
      } catch (err) {
        showToast(err.message, "bad");
      }
    });

    async function runCompare() {
      const selected = [...document.querySelectorAll(".cmp-cb:checked")].map((cb) => cb.value);
      const out = document.getElementById("compareOutput");
      if (selected.length < 2) {
        out.innerHTML = `<div class="banner banner-warn">Select at least two machines to compare.</div>`;
        return;
      }
      const res = await API.compareMachines(selected);
      const items = res.comparison || [];
      out.innerHTML = `
        <div class="card">
          <div class="card-header"><h3 class="card-title">Machine Comparison (${items.length} Selected)</h3></div>
          <div class="table-wrap" style="margin-bottom:1rem">
            <table>
              <thead>
                <tr>
                  <th>Machine</th>
                  <th>Health</th>
                  <th>Latest Risk</th>
                  <th>Avg Risk</th>
                  <th>Air / Proc (K)</th>
                  <th>Speed / Torque</th>
                  <th>Tool Wear</th>
                  <th>Warnings / Criticals</th>
                </tr>
              </thead>
              <tbody>
                ${items
                  .map((it) => {
                    const l = it.latest || {};
                    const st = it.stats || {};
                    return `
                    <tr>
                      <td><strong>${escapeHtml(it.machine.machine_id)}</strong></td>
                      <td>${l.health_status ? statusChip(l.health_status) : "—"}</td>
                      <td>${l.calibrated_prob != null ? (l.calibrated_prob * 100).toFixed(1) + "%" : "—"}</td>
                      <td>${(st.avg_probability * 100).toFixed(1)}%</td>
                      <td>${l.air_temp != null ? `${l.air_temp.toFixed(1)} / ${l.process_temp.toFixed(1)}` : "—"}</td>
                      <td>${l.rotational_speed != null ? `${Math.round(l.rotational_speed)} rpm / ${l.torque.toFixed(1)} Nm` : "—"}</td>
                      <td>${l.tool_wear != null ? l.tool_wear.toFixed(0) + " min" : "—"}</td>
                      <td>${st.warning_alerts}W / ${st.critical_alerts}C</td>
                    </tr>`;
                  })
                  .join("")}
              </tbody>
            </table>
          </div>
          <div class="chart-box-sm"><canvas id="cmpChartCanvas"></canvas></div>
        </div>
      `;

      const c = chartColors();
      const canvas = document.getElementById("cmpChartCanvas");
      if (compareChart) compareChart.destroy();
      compareChart = new Chart(canvas, {
        type: "bar",
        data: {
          labels: items.map((i) => i.machine.machine_id),
          datasets: [
            {
              label: "Latest Failure Prob (%)",
              data: items.map((i) => (i.latest?.calibrated_prob != null ? +(i.latest.calibrated_prob * 100).toFixed(2) : 0)),
              backgroundColor: c.bad,
              borderRadius: 4,
            },
            {
              label: "Avg Historical Risk (%)",
              data: items.map((i) => +(i.stats.avg_probability * 100).toFixed(2)),
              backgroundColor: c.accent,
              borderRadius: 4,
            },
            {
              label: "Warning + Critical Alerts",
              data: items.map((i) => i.stats.warning_alerts + i.stats.critical_alerts),
              backgroundColor: c.warn,
              borderRadius: 4,
            },
          ],
        },
        options: baseChartOptions(),
      });
    }

    document.getElementById("btnCompare").addEventListener("click", runCompare);
    if (machines.length >= 2) {
      runCompare();
    }
  },
};

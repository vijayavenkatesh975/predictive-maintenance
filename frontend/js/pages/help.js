/**
 * Page 3: "Help"
 * 5 visual steps, plain-language glossary, "How the risk is calculated",
 * "Show technical names" toggle (ON by default), and short FAQ under one screen.
 */

window.Pages = window.Pages || {};

window.Pages.help = {
  render(root) {
    let showTech = true;
    try {
      showTech = (localStorage.getItem(window.AppPrefs.TECH_NAMES_KEY) ?? "true") !== "false";
    } catch (_e) {}

    root.innerHTML = `
      <div class="btn-row" style="justify-content:space-between;margin-bottom:0.5rem">
        <h1 style="margin:0">How to Use This Tool</h1>
        <label class="btn btn-secondary btn-sm" style="cursor:pointer">
          <input id="chkTechNames" type="checkbox" ${showTech ? "checked" : ""} style="width:auto;margin:0">
          <span>Show technical names</span>
        </label>
      </div>
      <p class="lead">Check any machine in seconds—plain answers, no training required.</p>

      <div class="steps-grid">
        <div class="step-card"><div class="step-num">1</div><h3>Pick Type</h3><p class="helper-text" style="margin:0">Choose Light, Medium, or Heavy quality grade.</p></div>
        <div class="step-card"><div class="step-num">2</div><h3>Move Sliders</h3><p class="helper-text" style="margin:0">Set heat, speed, work load, and tool usage.</p></div>
        <div class="step-card"><div class="step-num">3</div><h3>Read Light</h3><p class="helper-text" style="margin:0">Green is Safe, Yellow is Watch, Red is Danger.</p></div>
        <div class="step-card"><div class="step-num">4</div><h3>Try Fixes</h3><p class="helper-text" style="margin:0">Click "Apply this" on any suggestion to see risk drop.</p></div>
        <div class="step-card"><div class="step-num">5</div><h3>Save Check</h3><p class="helper-text" style="margin:0">Save important checks to History anytime.</p></div>
      </div>

      <div class="grid-2">
        <div class="card">
          <h2>How the Risk Is Calculated</h2>
          <p class="helper-text" style="margin-top:0;font-size:0.95rem;color:var(--ink)">
            Every time you move a slider, two checks run together and we show the higher risk so no warning is missed:
          </p>
          <ul class="result-list">
            <li><strong>Safety limits check:</strong> Smoothly measures how close your heat gap, power load, overload strain, and tool usage are to known trouble limits.</li>
            <li><strong>Pattern check (AI):</strong> A trained model compares all 6 readings together against thousands of past machine cycles.</li>
            <li><strong>Traffic light:</strong> 0–25% is <strong>SAFE</strong>, 25–60% is <strong>WATCH</strong>, and above 60% is <strong>DANGER</strong>.</li>
          </ul>
          <h3 style="margin-top:0.85rem">Word Guide</h3>
          <ul class="result-list">
            <li><strong>Room / Working temperature:</strong> Heat around and inside the machine.</li>
            <li><strong>Spinning speed:</strong> How fast the shaft turns each minute.</li>
            <li><strong>Work load:</strong> How hard the machine is pushing.</li>
            <li><strong>Tool usage:</strong> Minutes the cutting tool has worked.</li>
          </ul>
        </div>

        <div class="card">
          <h2>Common Questions</h2>
          <p style="margin-top:0"><strong>What does the percentage mean?</strong><br>
          It shows how strongly these readings match risky machine conditions—from 0% (calm) to 100% (likely trouble).</p>
          <p><strong>What if it says Danger?</strong><br>
          Stop the machine when safe, check the highlighted machine part and "What is likely wrong", and follow the action step.</p>
          <p style="margin-bottom:0"><strong>Is this guaranteed?</strong><br>
          No. It is an estimate from sample data to help spot warning signs early, not a guarantee.</p>
        </div>
      </div>
    `;

    document.getElementById("chkTechNames")?.addEventListener("change", (e) => {
      const on = e.target.checked;
      try {
        localStorage.setItem(window.AppPrefs.TECH_NAMES_KEY, on ? "true" : "false");
      } catch (_err) {}
      window.AppPrefs.applyTechNamesPreference();
    });
  },
};

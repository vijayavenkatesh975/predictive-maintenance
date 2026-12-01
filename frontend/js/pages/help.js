/**
 * Page 3: "Help"
 * 5 short steps with simple icons, plain-language glossary, and short FAQ (under one screen).
 */

window.Pages = window.Pages || {};

window.Pages.help = {
  render(root) {
    root.innerHTML = `
      <h1>How to Use This Tool</h1>
      <p class="lead">Check any machine in seconds—no technical background needed.</p>

      <div class="steps-grid">
        <div class="step-card">
          <div class="step-num">1</div>
          <h3>Pick Machine Type</h3>
          <p class="helper-text" style="margin:0">Choose Light, Medium, or Heavy based on the machine's quality grade.</p>
        </div>
        <div class="step-card">
          <div class="step-num">2</div>
          <h3>Set the Readings</h3>
          <p class="helper-text" style="margin:0">Move the sliders or type numbers for heat, speed, work load, and tool usage.</p>
        </div>
        <div class="step-card">
          <div class="step-num">3</div>
          <h3>Read the Traffic Light</h3>
          <p class="helper-text" style="margin:0">Green means Safe, Yellow means Watch soon, Red means Stop and inspect.</p>
        </div>
        <div class="step-card">
          <div class="step-num">4</div>
          <h3>See Why &amp; What to Do</h3>
          <p class="helper-text" style="margin:0">Read the plain-English problem and the suggested next step.</p>
        </div>
        <div class="step-card">
          <div class="step-num">5</div>
          <h3>Save If Needed</h3>
          <p class="helper-text" style="margin:0">Click "Save this check" to keep a record in History or export it later.</p>
        </div>
      </div>

      <div class="grid-2">
        <div class="card">
          <h2>Simple Word Guide</h2>
          <ul class="result-list">
            <li><strong>Room temperature:</strong> How warm the air is around the machine.</li>
            <li><strong>Working temperature:</strong> How hot the machine is while running.</li>
            <li><strong>Spinning speed:</strong> How fast the main shaft turns each minute.</li>
            <li><strong>Work load (torque):</strong> How hard the machine is pushing or cutting.</li>
            <li><strong>Tool usage:</strong> Total minutes the cutting tool has worked since replacement.</li>
          </ul>
        </div>

        <div class="card">
          <h2>Common Questions</h2>
          <p style="margin-top:0"><strong>What does the percentage mean?</strong><br>
          It shows how likely this reading matches past trouble cases—from 0% (very calm) to 100% (very risky).</p>

          <p><strong>What if it says Danger?</strong><br>
          Pause the machine if safe to do so, read the "What to do" step, and inspect cooling, load, or the tool.</p>

          <p style="margin-bottom:0"><strong>Is this guaranteed?</strong><br>
          No. It is an estimate built from sample machine data to help you spot risks early, not a guarantee.</p>
        </div>
      </div>
    `;
  },
};

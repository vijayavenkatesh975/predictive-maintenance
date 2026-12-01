/**
 * Page 3: "Help"
 * - 5 quick steps + Show technical names toggle
 * - "Use on any device" (Phone, Tablet, Windows, Mac, Linux) auto-detected with copy buttons
 * - PWA "Install app" button (via beforeinstallprompt) + iPhone/Android/Desktop steps
 * - "Test my device" diagnostic button
 * - "How the risk is calculated", Word Guide, FAQ, and Troubleshooting table
 */

window.Pages = window.Pages || {};

function detectDefaultDeviceTab() {
  const ua = navigator.userAgent || "";
  const hasTouch = "ontouchstart" in window || navigator.maxTouchPoints > 0;
  const minDim = Math.min(window.innerWidth, window.innerHeight);

  if (/iPad|Tablet/i.test(ua) || (hasTouch && minDim >= 600 && /Android|Macintosh/i.test(ua))) {
    return "tablet";
  }
  if (/iPhone|Android|Mobile/i.test(ua) || (hasTouch && minDim < 600)) {
    return "phone";
  }
  if (/Mac/i.test(ua)) return "mac";
  if (/Linux/i.test(ua)) return "linux";
  return "windows";
}

function cmdBlock(cmdText) {
  return `
    <div class="cmd-box">
      <code>${escapeHtml(cmdText)}</code>
      <button type="button" class="btn btn-secondary btn-sm btn-copy-cmd" data-cmd="${escapeHtml(cmdText)}">Copy</button>
    </div>
  `;
}

const DEVICE_GUIDES = {
  phone: {
    label: "Phone (iPhone / Android)",
    html: `
      <p style="margin-top:0"><strong>Easiest way (Online):</strong> Open your Render website link in Safari or Chrome. Wait 30–60 seconds if the free server is waking up.</p>
      <p><strong>Same WiFi as your computer:</strong></p>
      <ol class="result-list">
        <li>On your computer, run the app in WiFi mode: ${cmdBlock("python run.py --lan")}</li>
        <li>Point your phone camera at the QR code shown in the computer window, or type the <code>http://...</code> address shown.</li>
        <li>Make sure both your phone and computer are on the <strong>same WiFi</strong> (turn off VPN if it fails to load).</li>
      </ol>
    `,
  },
  tablet: {
    label: "Tablet (iPad / Android Tablet)",
    html: `
      <p style="margin-top:0"><strong>Easiest way (Online):</strong> Open your Render website link in your tablet browser and save it to your Home Screen.</p>
      <p><strong>Same WiFi as your computer:</strong></p>
      <ol class="result-list">
        <li>Start the app on your computer with WiFi sharing turned on: ${cmdBlock("python run.py --lan")}</li>
        <li>Open the <code>http://&lt;your-computer-ip&gt;:5000</code> address printed in the terminal (or scan the QR code).</li>
      </ol>
    `,
  },
  windows: {
    label: "Windows (10 / 11)",
    html: `
      <p style="margin-top:0"><strong>One-click way:</strong> Double-click <code>start.bat</code> in the project folder. It sets everything up and opens your browser.</p>
      <p><strong>Step-by-step (no experience needed):</strong></p>
      <ol class="result-list">
        <li>Install <strong>Python 3.12</strong> from python.org (important: tick <em>"Add Python to PATH"</em>).</li>
        <li>Open the project folder, click the top address bar, type <code>cmd</code>, and press Enter.</li>
        <li>Create and turn on the tool box (virtual environment): ${cmdBlock("python -m venv venv")} ${cmdBlock("venv\\Scripts\\activate")}</li>
        <li>Install libraries: ${cmdBlock("pip install -r requirements.txt")}</li>
        <li>Start the app and open <code>http://localhost:5000</code>: ${cmdBlock("python run.py")}</li>
      </ol>
    `,
  },
  mac: {
    label: "Mac (macOS)",
    html: `
      <p style="margin-top:0"><strong>One-click way:</strong> Run <code>chmod +x start.sh</code> once, then run <code>./start.sh</code>.</p>
      <ol class="result-list">
        <li>Install <strong>Python 3.12</strong> from python.org or Homebrew: ${cmdBlock("brew install python@3.12")}</li>
        <li>Open Terminal inside the project folder and create your virtual environment: ${cmdBlock("python3 -m venv venv")} ${cmdBlock("source venv/bin/activate")}</li>
        <li>Install libraries: ${cmdBlock("pip install -r requirements.txt")}</li>
        <li>Note: Mac AirPlay Receiver often uses port 5000, so port 5001 is safest: ${cmdBlock("PORT=5001 python3 run.py")}</li>
      </ol>
    `,
  },
  linux: {
    label: "Linux (Ubuntu / Fedora / Arch)",
    html: `
      <p style="margin-top:0"><strong>One-click way:</strong> ${cmdBlock("chmod +x start.sh && ./start.sh")}</p>
      <ol class="result-list">
        <li>Install Python 3.12 + venv + pip (Ubuntu/Debian example): ${cmdBlock("sudo apt install python3 python3-venv python3-pip")}</li>
        <li>Create and activate virtual environment: ${cmdBlock("python3 -m venv venv && source venv/bin/activate")}</li>
        <li>Install libraries and start: ${cmdBlock("pip install -r requirements.txt")} ${cmdBlock("python3 run.py")}</li>
      </ol>
    `,
  },
};

window.Pages.help = {
  render(root) {
    let showTech = true;
    try {
      showTech = (localStorage.getItem(window.AppPrefs.TECH_NAMES_KEY) ?? "true") !== "false";
    } catch (_e) {}

    const detectedTab = detectDefaultDeviceTab();

    root.innerHTML = `
      <div class="btn-row" style="justify-content:space-between;margin-bottom:0.5rem">
        <h1 style="margin:0">Help &amp; Get Started</h1>
        <label class="btn btn-secondary btn-sm" style="cursor:pointer">
          <input id="chkTechNames" type="checkbox" ${showTech ? "checked" : ""} style="width:auto;margin:0">
          <span>Show technical names</span>
        </label>
      </div>
      <p class="lead">Plain instructions for using this tool on any phone, tablet, or computer.</p>

      <div class="steps-grid">
        <div class="step-card"><div class="step-num">1</div><h3>Pick Type</h3><p class="helper-text" style="margin:0">Choose Light, Medium, or Heavy quality grade.</p></div>
        <div class="step-card"><div class="step-num">2</div><h3>Move Sliders</h3><p class="helper-text" style="margin:0">Set heat, speed, work load, and tool usage.</p></div>
        <div class="step-card"><div class="step-num">3</div><h3>Read Light</h3><p class="helper-text" style="margin:0">Green is Safe, Yellow is Watch, Red is Danger.</p></div>
        <div class="step-card"><div class="step-num">4</div><h3>Try Fixes</h3><p class="helper-text" style="margin:0">Tap "Apply this" on any suggestion to lower risk.</p></div>
        <div class="step-card"><div class="step-num">5</div><h3>Save Check</h3><p class="helper-text" style="margin:0">Save checks to History or export as a spreadsheet.</p></div>
      </div>

      <!-- Use on any device -->
      <section class="card" style="margin-bottom:1.15rem">
        <div class="btn-row" style="justify-content:space-between;margin-bottom:0.65rem">
          <h2 style="margin:0">Use on Any Device</h2>
          <span class="helper-text" style="margin:0">Detected: <strong>${escapeHtml(DEVICE_GUIDES[detectedTab].label)}</strong></span>
        </div>

        <div class="device-tabs" role="tablist" aria-label="Choose your device">
          ${["phone", "tablet", "windows", "mac", "linux"]
            .map(
              (k) => `
            <button type="button" class="device-tab ${k === detectedTab ? "active" : ""}" data-dev="${k}" role="tab" aria-selected="${k === detectedTab}">
              ${k === "phone" ? "Phone" : k === "tablet" ? "Tablet" : k === "windows" ? "Windows" : k === "mac" ? "Mac" : "Linux"}
            </button>`
            )
            .join("")}
        </div>

        <div id="deviceGuideBody"></div>
      </section>

      <!-- Install as app (PWA) + Test my device -->
      <div class="grid-2" style="margin-bottom:1.15rem">
        <section class="card">
          <h2>Install as an App</h2>
          <p class="helper-text" style="margin-top:0;font-size:0.94rem;color:var(--ink)">
            You can add this tool to your phone or computer like a normal app (works full-screen and loads faster):
          </p>
          <div style="margin-bottom:0.65rem">
            <button id="btnInstallPwa" type="button" class="btn btn-primary btn-sm" style="display:none">Install app</button>
            <span id="pwaHint" class="helper-text">Use the steps below for your browser:</span>
          </div>
          <ul class="result-list">
            <li><strong>iPhone / iPad (Safari):</strong> Tap the <strong>Share</strong> button (square with arrow), then tap <strong>Add to Home Screen</strong>.</li>
            <li><strong>Android (Chrome):</strong> Tap the <strong>3-dot menu</strong>, then tap <strong>Install app</strong> (or Add to Home screen).</li>
            <li><strong>Windows / Mac (Chrome or Edge):</strong> Click the small <strong>Install icon</strong> on the right side of the address bar.</li>
          </ul>
        </section>

        <section class="card">
          <h2>Test My Device</h2>
          <p class="helper-text" style="margin-top:0;font-size:0.94rem;color:var(--ink)">
            Check if your browser, screen, touch, and server connection are ready right now.
          </p>
          <button id="btnTestDevice" type="button" class="btn btn-primary btn-sm">Test my device</button>
          <div id="deviceTestOut" style="margin-top:0.75rem" aria-live="polite"></div>
        </section>
      </div>

      <!-- How risk works + FAQ -->
      <div class="grid-2" style="margin-bottom:1.15rem">
        <div class="card">
          <h2>How the Risk Is Calculated</h2>
          <ul class="result-list">
            <li><strong>Safety limits check:</strong> Measures how close heat gap, power, overload strain, and tool usage are to known trouble limits.</li>
            <li><strong>Pattern check (AI):</strong> Compares all 6 readings together against thousands of past machine cycles.</li>
            <li><strong>Traffic light:</strong> 0–25% is <strong>SAFE</strong>, 25–60% is <strong>WATCH</strong>, above 60% is <strong>DANGER</strong>.</li>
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

      <!-- Troubleshooting Table -->
      <section class="card">
        <h2>Troubleshooting (Common Problems &amp; Fixes)</h2>
        <div class="table-wrap">
          <table>
            <thead>
              <tr><th>Problem</th><th>Simple Fix</th></tr>
            </thead>
            <tbody>
              <tr><td><strong>"python is not recognized" / "python3: command not found"</strong></td><td>Install Python 3.12 from python.org. On Windows, tick <em>"Add Python to PATH"</em> and reopen your command window.</td></tr>
              <tr><td><strong>"pip install fails"</strong></td><td>Update pip first (<code>python -m pip install --upgrade pip</code>). On Mac, run <code>xcode-select --install</code> if a build fails. Use Python 3.12.</td></tr>
              <tr><td><strong>"Port 5000 already in use"</strong></td><td>Another app (like Mac AirPlay Receiver) is using port 5000. Run on port 5001: <code>set PORT=5001</code> (Windows) or <code>PORT=5001 python3 run.py</code> (Mac/Linux).</td></tr>
              <tr><td><strong>"Page doesn't load on phone"</strong></td><td>Make sure phone and computer are on the same WiFi, turn off VPN, allow Python through your firewall, and run <code>python run.py --lan</code>.</td></tr>
              <tr><td><strong>"First load is slow on Render"</strong></td><td>The free cloud server goes to sleep after 15 minutes with no visitors. Wait 30–60 seconds on the first load for it to wake up.</td></tr>
              <tr><td><strong>"Model file error / version mismatch"</strong></td><td>Make sure the <code>models/</code> folder is intact and reinstall exact versions: <code>pip install -r requirements.txt</code>.</td></tr>
              <tr><td><strong>"Blank page / old version showing"</strong></td><td>Do a hard refresh: <strong>Ctrl + Shift + R</strong> (Windows/Linux) or <strong>Cmd + Shift + R</strong> (Mac). In DevTools → Application → Service Workers, click Unregister.</td></tr>
              <tr><td><strong>"Database locked / data lost on Render"</strong></td><td>Free Render servers reset local files when they restart. Export your History as CSV if you need to keep records permanently.</td></tr>
            </tbody>
          </table>
        </div>
      </section>
    `;

    const guideBody = document.getElementById("deviceGuideBody");

    function wireCopyButtons() {
      guideBody.querySelectorAll(".btn-copy-cmd").forEach((b) => {
        b.addEventListener("click", async () => {
          try {
            await navigator.clipboard.writeText(b.dataset.cmd);
            b.textContent = "Copied!";
            setTimeout(() => (b.textContent = "Copy"), 1500);
          } catch (_e) {
            showToast("Select and copy the command manually.");
          }
        });
      });
    }

    function selectDeviceTab(key) {
      root.querySelectorAll(".device-tab").forEach((t) => {
        const active = t.dataset.dev === key;
        t.classList.toggle("active", active);
        t.setAttribute("aria-selected", active ? "true" : "false");
      });
      guideBody.innerHTML = DEVICE_GUIDES[key].html;
      wireCopyButtons();
    }

    root.querySelectorAll(".device-tab").forEach((t) => {
      t.addEventListener("click", () => selectDeviceTab(t.dataset.dev));
    });
    selectDeviceTab(detectedTab);

    // PWA Install prompt button
    const btnInstall = document.getElementById("btnInstallPwa");
    const syncInstallBtn = () => {
      if (window.__deferredInstallPrompt && btnInstall) {
        btnInstall.style.display = "inline-flex";
      }
    };
    syncInstallBtn();
    window.addEventListener("pwa-install-available", syncInstallBtn);

    btnInstall?.addEventListener("click", async () => {
      const promptEv = window.__deferredInstallPrompt;
      if (!promptEv) return;
      promptEv.prompt();
      await promptEv.userChoice;
      window.__deferredInstallPrompt = null;
      btnInstall.style.display = "none";
    });

    // Test my device button
    document.getElementById("btnTestDevice")?.addEventListener("click", async () => {
      const out = document.getElementById("deviceTestOut");
      const browserOk = typeof window.fetch === "function" && typeof window.AbortController === "function";
      const screenOk = window.innerWidth >= 320;
      const touchSupport = "ontouchstart" in window || navigator.maxTouchPoints > 0;
      let serverOk = false;
      let latencyMs = 0;

      const t0 = performance.now();
      try {
        serverOk = await API.pingHealth();
        latencyMs = Math.round(performance.now() - t0);
      } catch (_e) {}

      out.innerHTML = `
        <ul class="result-list">
          <li>${browserOk ? "✓" : "✕"} <strong>Browser supported:</strong> ${browserOk ? "Yes (modern features ready)" : "Please update your browser to Chrome, Edge, Safari, or Firefox."}</li>
          <li>${screenOk ? "✓" : "✕"} <strong>Screen size:</strong> ${window.innerWidth} × ${window.innerHeight} px (${window.innerWidth < 860 ? "Mobile layout" : "Desktop layout"})</li>
          <li>✓ <strong>Touch input:</strong> ${touchSupport ? "Touch screen detected" : "Mouse / keyboard detected"}</li>
          <li>${serverOk ? "✓" : "✕"} <strong>Server connection:</strong> ${serverOk ? `Connected (${latencyMs} ms)` : "Cannot reach server. Make sure the app is running or wait 30s if Render is waking up."}</li>
        </ul>
      `;
    });

    // Show technical names toggle
    document.getElementById("chkTechNames")?.addEventListener("change", (e) => {
      const on = e.target.checked;
      try {
        localStorage.setItem(window.AppPrefs.TECH_NAMES_KEY, on ? "true" : "false");
      } catch (_err) {}
      window.AppPrefs.applyTechNamesPreference();
    });
  },
};

/**
 * Router, localStorage dark mode + technical-names toggle, low-end detection, and Render /health warm-up.
 */

(function () {
  const THEME_KEY = "machine_check_theme";
  const TECH_NAMES_KEY = "show_tech_names";

  function applyTheme(dark) {
    document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
    const btn = document.getElementById("themeToggle");
    if (btn) btn.textContent = dark ? "Light mode" : "Dark mode";
  }

  function applyTechNamesPreference() {
    let show = "true";
    try {
      show = localStorage.getItem(TECH_NAMES_KEY) ?? "true";
    } catch (_e) {}
    document.body.classList.toggle("hide-tech-names", show === "false");
  }

  function detectLowEndDevice() {
    const cores = navigator.hardwareConcurrency || 8;
    const saveData = navigator.connection?.saveData || false;
    const slowNet = ["slow-2g", "2g"].includes(navigator.connection?.effectiveType || "");
    if (cores <= 4 || saveData || slowNet) {
      document.body.classList.add("low-end");
    }
  }

  function initTheme() {
    let saved = "light";
    try {
      saved = localStorage.getItem(THEME_KEY) || "light";
    } catch (_e) {}
    applyTheme(saved === "dark");

    document.getElementById("themeToggle")?.addEventListener("click", () => {
      const nextDark = document.documentElement.getAttribute("data-theme") !== "dark";
      applyTheme(nextDark);
      try {
        localStorage.setItem(THEME_KEY, nextDark ? "dark" : "light");
      } catch (_e) {}
      if ((window.location.hash || "").startsWith("#/advanced")) {
        route();
      }
    });
  }

  function route() {
    const raw = (window.location.hash || "#/check").replace(/^#\/?/, "").split("?")[0];
    const name = raw || "check";
    const root = document.getElementById("appRoot");

    document.querySelectorAll(".nav-tab").forEach((el) => {
      el.classList.toggle("active", el.getAttribute("data-route") === name);
    });

    const pages = {
      check: window.Pages?.check,
      history: window.Pages?.history,
      help: window.Pages?.help,
      advanced: window.Pages?.advanced,
    };

    const page = pages[name] || pages.check;
    if (page && root) {
      root.classList.remove("page-enter");
      void root.offsetWidth; // restart lightweight enter transition
      root.classList.add("page-enter");
      page.render(root);
    }
  }

  window.AppPrefs = {
    applyTechNamesPreference,
    TECH_NAMES_KEY,
  };

  // Capture PWA beforeinstallprompt for the Help page "Install app" button
  window.__deferredInstallPrompt = null;
  window.addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    window.__deferredInstallPrompt = e;
    window.dispatchEvent(new CustomEvent("pwa-install-available"));
  });

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("/sw.js").catch(() => {});
  }

  window.addEventListener("hashchange", route);
  window.addEventListener("DOMContentLoaded", () => {
    detectLowEndDevice();
    applyTechNamesPreference();
    initTheme();
    // Wake Render server on page load without blocking UI
    API.pingHealth().catch(() => {});
    route();
  });
})();

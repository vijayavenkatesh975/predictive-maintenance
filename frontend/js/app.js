/**
 * Simple hash router and dark-mode toggle persisted in localStorage.
 */

(function () {
  const THEME_KEY = "machine_check_theme";

  function applyTheme(dark) {
    document.documentElement.setAttribute("data-theme", dark ? "dark" : "light");
    const btn = document.getElementById("themeToggle");
    if (btn) btn.textContent = dark ? "Light mode" : "Dark mode";
  }

  function initTheme() {
    let saved = "light";
    try {
      saved = localStorage.getItem(THEME_KEY) || "light";
    } catch (e) {}
    applyTheme(saved === "dark");

    document.getElementById("themeToggle")?.addEventListener("click", () => {
      const currentlyDark = document.documentElement.getAttribute("data-theme") === "dark";
      const nextDark = !currentlyDark;
      applyTheme(nextDark);
      try {
        localStorage.setItem(THEME_KEY, nextDark ? "dark" : "light");
      } catch (e) {}
      // Re-render current page if on Advanced so Chart.js updates theme colors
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
      page.render(root);
    }
  }

  window.addEventListener("hashchange", route);
  window.addEventListener("DOMContentLoaded", () => {
    initTheme();
    route();
  });
})();

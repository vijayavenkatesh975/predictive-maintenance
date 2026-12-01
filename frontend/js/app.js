/**
 * Application Hash Router, Theme Switcher (in-memory), and Responsive Sidebar Controller.
 */

(function () {
  let darkTheme = false;
  let activeCleanup = null;

  const ROUTES = {
    overview: () => window.Pages.overview,
    predict: () => window.Pages.predict,
    live: () => window.Pages.live,
    machines: () => window.Pages.machines,
    analytics: () => window.Pages.analytics,
    alerts: () => window.Pages.alerts,
    history: () => window.Pages.history,
    models: () => window.Pages.models,
    settings: () => window.Pages.settings,
    instructions: () => window.Pages.instructions,
  };

  function navigate() {
    if (typeof activeCleanup === "function") {
      try {
        activeCleanup();
      } catch (e) {
        console.error(e);
      }
      activeCleanup = null;
    }

    const rawHash = (window.location.hash || "#/overview").replace(/^#\/?/, "");
    const parts = rawHash.split("/");
    const rootRoute = parts[0] || "overview";

    const rootEl = document.getElementById("pageRoot");
    const titleEl = document.getElementById("pageTitle");

    // Highlight sidebar item
    document.querySelectorAll(".nav-link").forEach((a) => {
      const target = a.getAttribute("data-route");
      const isMatch = target === rootRoute || (rootRoute === "machine" && target === "live");
      a.classList.toggle("active", isMatch);
    });

    // Close mobile sidebar after click
    document.getElementById("sidebar")?.classList.remove("open");

    if (rootRoute === "machine" && parts[1] && window.Pages.machineDetail) {
      const mid = decodeURIComponent(parts[1]);
      titleEl.textContent = `Machine Detail: ${mid}`;
      activeCleanup = window.Pages.machineDetail.cleanup || null;
      window.Pages.machineDetail.render(rootEl, mid);
      return;
    }

    const pageFactory = ROUTES[rootRoute] || ROUTES.overview;
    const page = pageFactory ? pageFactory() : null;
    if (!page) {
      titleEl.textContent = "Loading...";
      rootEl.innerHTML = `<div class="card"><p class="muted">Module "${escapeHtml(rootRoute)}" is being loaded.</p></div>`;
      return;
    }

    titleEl.textContent = page.title || "Predictive Maintenance";
    activeCleanup = page.cleanup || null;
    page.render(rootEl);
  }

  function initShell() {
    const themeBtn = document.getElementById("themeToggle");
    themeBtn?.addEventListener("click", () => {
      darkTheme = !darkTheme;
      document.documentElement.setAttribute("data-theme", darkTheme ? "dark" : "light");
      themeBtn.textContent = darkTheme ? "Light Mode" : "Dark Mode";
      navigate(); // re-render charts with updated theme colors
    });

    document.getElementById("menuToggle")?.addEventListener("click", () => {
      document.getElementById("sidebar")?.classList.toggle("open");
    });

    window.addEventListener("hashchange", navigate);
    navigate();
  }

  window.AppRouter = { navigate };
  window.addEventListener("DOMContentLoaded", initShell);
})();

/**
 * Shared Chart.js theme configuration (theme-aware grid, typography, rounded bars, area gradient).
 */

function chartColors() {
  const dark = document.documentElement.getAttribute("data-theme") === "dark";
  return {
    ink: dark ? "#E8EFF7" : "#0F1E2E",
    muted: dark ? "#93A5B8" : "#5B6B7B",
    grid: dark ? "rgba(255,255,255,0.08)" : "rgba(15,30,46,0.07)",
    accent: "#2F80ED",
    ok: "#16A34A",
    warn: "#F59E0B",
    bad: "#DC2626",
    palette: ["#2F80ED", "#16A34A", "#F59E0B", "#DC2626", "#7C3AED", "#0891B2", "#EA580C"],
  };
}

function makeAreaGradient(ctx, colorHex) {
  const grad = ctx.createLinearGradient(0, 0, 0, 260);
  grad.addColorStop(0, colorHex + "44");
  grad.addColorStop(1, colorHex + "04");
  return grad;
}

function baseChartOptions(extra = {}) {
  const c = chartColors();
  return {
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        labels: {
          color: c.ink,
          boxWidth: 12,
          font: { family: "Inter, Segoe UI, sans-serif", size: 12 },
        },
      },
      ...(extra.plugins || {}),
    },
    scales: extra.scales === false
      ? undefined
      : {
          x: {
            ticks: { color: c.muted, font: { size: 11 } },
            grid: { color: c.grid },
            ...(extra.scales?.x || {}),
          },
          y: {
            ticks: { color: c.muted, font: { size: 11 } },
            grid: { color: c.grid },
            ...(extra.scales?.y || {}),
          },
        },
    ...Object.fromEntries(
      Object.entries(extra).filter(([k]) => k !== "plugins" && k !== "scales")
    ),
  };
}

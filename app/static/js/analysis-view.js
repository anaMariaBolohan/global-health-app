// DOM and Plotly rendering layer for the /analysis page.

import { clear, el, renderMetricCards, renderTable } from "./dom.js";

const PLOT_CONFIG = {
  responsive: true,
  displaylogo: false,
  modeBarButtonsToRemove: ["lasso2d", "select2d"],
};

export function showError(panel, message) {
  const banner = panel.querySelector("[data-error]");
  banner.textContent = message;
  banner.hidden = false;
  const takeawayEl = panel.querySelector("[data-takeaway]");
  if (takeawayEl) {
    takeawayEl.hidden = true;
    clear(takeawayEl);
  }
  panel.querySelector("[data-status]").textContent = "";
  clear(panel.querySelector("[data-summary]"));
  clear(panel.querySelector("[data-table]"));
  const plotEl = panel.querySelector("[data-plot]");
  if (window.Plotly) {
    window.Plotly.purge(plotEl);
  }
  clear(plotEl);
}

export function showLoading(panel) {
  const banner = panel.querySelector("[data-error]");
  banner.hidden = true;
  banner.textContent = "";
  panel.querySelector("[data-status]").textContent = "Computing on server…";
}

export function renderAnalysisResult(panel, presentation, figure) {
  const banner = panel.querySelector("[data-error]");
  banner.hidden = true;
  banner.textContent = "";

  const takeawayEl = panel.querySelector("[data-takeaway]");
  if (takeawayEl && presentation.takeaway) {
    clear(takeawayEl);
    takeawayEl.className = presentation.takeawayWarm ? "takeaway takeaway-warm" : "takeaway";
    takeawayEl.appendChild(el("strong", "Key finding: "));
    takeawayEl.appendChild(document.createTextNode(presentation.takeaway));
    takeawayEl.hidden = false;
  }

  panel.querySelector("[data-status]").textContent = presentation.status;
  renderMetricCards(panel.querySelector("[data-summary]"), presentation.cards);
  renderTable(panel.querySelector("[data-table]"), presentation.headers, presentation.rows);

  const plotEl = panel.querySelector("[data-plot]");
  if (window.Plotly && figure) {
    window.Plotly.react(plotEl, figure.data || [], figure.layout || {}, PLOT_CONFIG);
  }
}

// Safe DOM and Plotly view helpers for the Vita-styled /classification page.

import {
  buildVerdict,
  changedSettings,
  comparisonBarFigure,
  formatParams,
  settingSnapshot,
} from "./classification-model.js";
import { clear, el, renderTable } from "./dom.js";
import { formatMetric, formatNumber } from "./format.js";

const PLOT_CONFIG = { responsive: true, displaylogo: false };

export function renderAlgorithmParameters(container, descriptionEl, algorithm) {
  clear(container);
  descriptionEl.textContent = algorithm.description || "";
  if (!algorithm.parameters || algorithm.parameters.length === 0) {
    container.appendChild(
      el("p", "No hyperparameters — uses majority class in each training fold.", {
        className: "status-line",
      })
    );
    return;
  }

  for (const spec of algorithm.parameters) {
    const label = el("label", spec.label);
    if (spec.kind === "choice") {
      const select = el("select", "", {
        name: `param_${spec.name}`,
        "data-param-name": spec.name,
        "data-param-kind": spec.kind,
      });
      for (const choice of spec.choices) {
        const opt = el("option", choice, { value: choice });
        if (String(choice) === String(spec.default)) {
          opt.selected = true;
        }
        select.appendChild(opt);
      }
      label.appendChild(select);
    } else {
      const input = el("input", "", {
        type: "number",
        name: `param_${spec.name}`,
        "data-param-name": spec.name,
        "data-param-kind": spec.kind,
        value: spec.default,
        min: spec.minimum,
        max: spec.maximum,
        step: spec.kind === "int" ? "1" : "any",
        required: true,
      });
      label.appendChild(input);
    }
    container.appendChild(label);
  }
}

function makeProgressRing(ratio) {
  const svgNS = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(svgNS, "svg");
  svg.setAttribute("class", "tile-ring");
  svg.setAttribute("viewBox", "0 0 40 40");
  svg.setAttribute("aria-hidden", "true");

  const r = 15.5;
  const circ = 2 * Math.PI * r;
  const clamped = ratio === null || ratio === undefined ? 0 : Math.max(0, Math.min(1, ratio));

  const track = document.createElementNS(svgNS, "circle");
  track.setAttribute("cx", "20");
  track.setAttribute("cy", "20");
  track.setAttribute("r", String(r));
  track.setAttribute("fill", "none");
  track.setAttribute("stroke", "rgba(19, 23, 30, 0.18)");
  track.setAttribute("stroke-width", "4");
  svg.appendChild(track);

  if (ratio !== null && ratio !== undefined) {
    const arc = document.createElementNS(svgNS, "circle");
    arc.setAttribute("cx", "20");
    arc.setAttribute("cy", "20");
    arc.setAttribute("r", String(r));
    arc.setAttribute("fill", "none");
    arc.setAttribute("stroke", "#13171e");
    arc.setAttribute("stroke-width", "4");
    arc.setAttribute("stroke-linecap", "round");
    arc.setAttribute("stroke-dasharray", `${(clamped * circ).toFixed(1)} ${circ.toFixed(1)}`);
    arc.setAttribute("transform", "rotate(-90 20 20)");
    svg.appendChild(arc);
  }

  const txt = document.createElementNS(svgNS, "text");
  txt.setAttribute("x", "20");
  txt.setAttribute("y", "23.5");
  txt.setAttribute("text-anchor", "middle");
  txt.textContent = ratio === null || ratio === undefined ? "—" : `${Math.round(clamped * 100)}%`;
  svg.appendChild(txt);

  return svg;
}

function makeVitaTile({ label, value, rawRatio, colorClass, symbol }) {
  const tile = el("div", "", { className: `vita-tile ${colorClass}` });
  const left = el("div", "", { className: "tile-left" });
  left.appendChild(el("div", symbol, { className: "tile-icon", "aria-hidden": "true" }));
  const textWrap = el("div");
  textWrap.appendChild(el("span", label, { className: "tile-label" }));
  textWrap.appendChild(el("span", value, { className: "tile-value" }));
  left.appendChild(textWrap);
  tile.appendChild(left);
  tile.appendChild(makeProgressRing(rawRatio));
  return tile;
}

function renderConfusionGrid(container, m) {
  clear(container);
  container.appendChild(el("div", "", { className: "cm-head" }));
  container.appendChild(el("div", "Predicted Positive (1)", { className: "cm-head" }));
  container.appendChild(el("div", "Predicted Negative (0)", { className: "cm-head" }));

  container.appendChild(el("div", "Actual Positive (1)", { className: "cm-head cm-row-head" }));
  const tpCell = el("div", "", { className: "cm-cell cm-tp" });
  tpCell.appendChild(el("span", "TP · TRUE POSITIVE", { className: "cm-code" }));
  tpCell.appendChild(el("span", String(m.tp), { className: "cm-count" }));
  tpCell.appendChild(el("span", "Caught high malaria drop", { className: "cm-caption" }));
  container.appendChild(tpCell);

  const fnCell = el("div", "", { className: "cm-cell cm-fn" });
  fnCell.appendChild(el("span", "FN · FALSE NEGATIVE", { className: "cm-code" }));
  fnCell.appendChild(el("span", String(m.fn), { className: "cm-count" }));
  fnCell.appendChild(el("span", "Missed high malaria drop", { className: "cm-caption" }));
  container.appendChild(fnCell);

  container.appendChild(el("div", "Actual Negative (0)", { className: "cm-head cm-row-head" }));
  const fpCell = el("div", "", { className: "cm-cell cm-fp" });
  fpCell.appendChild(el("span", "FP · FALSE POSITIVE", { className: "cm-code" }));
  fpCell.appendChild(el("span", String(m.fp), { className: "cm-count" }));
  fpCell.appendChild(el("span", "False alarm on low drop", { className: "cm-caption" }));
  container.appendChild(fpCell);

  const tnCell = el("div", "", { className: "cm-cell cm-tn" });
  tnCell.appendChild(el("span", "TN · TRUE NEGATIVE", { className: "cm-code" }));
  tnCell.appendChild(el("span", String(m.tn), { className: "cm-count" }));
  tnCell.appendChild(el("span", "Caught low malaria drop", { className: "cm-caption" }));
  container.appendChild(tnCell);
}

export function renderLastRun(entry, baselineEntry = null) {
  const section = document.getElementById("latest-run-section");
  section.hidden = false;

  const r = entry.result;
  const m = r.metrics;
  document.getElementById("latest-run-heading").textContent =
    `Run #${entry.id} — ${r.algorithm_label} (${r.validation.toUpperCase()})`;

  const bestSuffix = r.best_parameters ? ` · Best: ${formatParams(r.best_parameters)}` : "";
  document.getElementById("latest-run-meta").textContent =
    `${r.n_evaluated}/${r.n_total} countries · ${r.elapsed_ms} ms${bestSuffix}`;

  // Spectrum accuracy gauge
  const accVal = m.accuracy !== null && m.accuracy !== undefined ? m.accuracy : 0;
  document.getElementById("accuracy-big").textContent =
    m.accuracy !== null ? `${(m.accuracy * 100).toFixed(1)}%` : "N/A";
  document.getElementById("accuracy-marker").style.left = `${Math.max(2, Math.min(98, accVal * 100))}%`;

  const verdict = buildVerdict(entry, baselineEntry);
  const badgeEl = document.getElementById("verdict-badge");
  badgeEl.textContent = verdict.badge;
  badgeEl.className = verdict.warn ? "spectrum-badge spectrum-badge-warn" : "spectrum-badge";

  const takeawayEl = document.getElementById("verdict-takeaway");
  clear(takeawayEl);
  takeawayEl.className = verdict.warn ? "takeaway takeaway-warm" : "takeaway";
  takeawayEl.appendChild(el("strong", "Summary: "));
  takeawayEl.appendChild(document.createTextNode(verdict.text));
  takeawayEl.hidden = false;

  // 4 signature Vita metric tiles with live radial progress rings
  const metricsEl = document.getElementById("latest-metrics");
  clear(metricsEl);
  metricsEl.appendChild(
    makeVitaTile({
      label: "Sensitivity (Recall)",
      value: formatMetric(m.sensitivity),
      rawRatio: m.sensitivity,
      colorClass: "tile-mint",
      symbol: "✓",
    })
  );
  metricsEl.appendChild(
    makeVitaTile({
      label: "Specificity",
      value: formatMetric(m.specificity),
      rawRatio: m.specificity,
      colorClass: "tile-periwinkle",
      symbol: "◎",
    })
  );
  metricsEl.appendChild(
    makeVitaTile({
      label: "Precision",
      value: formatMetric(m.precision),
      rawRatio: m.precision,
      colorClass: "tile-apricot",
      symbol: "◈",
    })
  );
  metricsEl.appendChild(
    makeVitaTile({
      label: "Neg. Predictive (NPV)",
      value: formatMetric(m.npv),
      rawRatio: m.npv,
      colorClass: "tile-sky",
      symbol: "◇",
    })
  );

  // Visual 2x2 Confusion Matrix
  renderConfusionGrid(document.getElementById("confusion-matrix"), m);

  const wrong = r.predictions.filter((p) => p.actual !== p.predicted);
  document.getElementById("misclassified-summary").textContent =
    `Misclassified countries (${wrong.length} of ${r.n_evaluated} evaluated)`;

  const misTable = document.getElementById("misclassified-table");
  if (wrong.length === 0) {
    renderTable(misTable, ["Result"], [["All evaluated countries were classified correctly."]]);
  } else {
    renderTable(
      misTable,
      ["Country", "Subregion", "Reduction (2000–04 → 2015–19)", "Actual", "Predicted"],
      wrong.map((p) => [
        `${p.country_name} (${p.country_iso3})`,
        p.subregion,
        formatNumber(p.reduction, 1),
        String(p.actual),
        String(p.predicted),
      ])
    );
  }
}

function maybeHighlight(text, isChanged) {
  if (!isChanged) {
    return text;
  }
  return el("span", text, { className: "changed-setting" });
}

export function renderHistory(history, onToggle) {
  const entries = history.all();
  const checked = history.checkedEntries();
  const diff = changedSettings(checked);

  const table = document.getElementById("history-table");
  const chartEl = document.getElementById("comparison-chart");

  if (!entries.length) {
    renderTable(table, ["Status"], [["No runs recorded yet."]]);
    if (window.Plotly) {
      window.Plotly.purge(chartEl);
    }
    clear(chartEl);
    return;
  }

  const headers = [
    "Compare",
    "Run",
    "Algorithm",
    "Validation",
    "Threshold",
    "Scale",
    "Params / Best",
    "Sens.",
    "Spec.",
    "Prec.",
    "NPV",
    "Acc.",
  ];

  const rows = entries.map((entry) => {
    const snap = settingSnapshot(entry);
    const isChecked = history.isChecked(entry.id);
    const checkbox = el("input", "", { type: "checkbox", checked: isChecked });
    checkbox.addEventListener("change", () => onToggle(entry.id, checkbox.checked));
    const m = entry.result.metrics;
    const highlight = (key, text) => maybeHighlight(text, isChecked && diff.has(key));

    return [
      checkbox,
      `#${entry.id}`,
      highlight("algorithm", snap.algorithm.toUpperCase()),
      highlight("validation", snap.validation),
      highlight("threshold", snap.threshold),
      highlight("scale", snap.scale),
      highlight("parameters", snap.parameters),
      formatMetric(m.sensitivity, 2),
      formatMetric(m.specificity, 2),
      formatMetric(m.precision, 2),
      formatMetric(m.npv, 2),
      formatMetric(m.accuracy, 2),
    ];
  });

  renderTable(table, headers, rows);

  const fig = comparisonBarFigure(checked);
  if (window.Plotly && fig) {
    window.Plotly.react(chartEl, fig.data, fig.layout, PLOT_CONFIG);
  } else {
    if (window.Plotly) {
      window.Plotly.purge(chartEl);
    }
    clear(chartEl);
  }
}

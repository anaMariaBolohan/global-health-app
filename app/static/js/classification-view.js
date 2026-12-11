// Safe DOM and Plotly view helpers for the /classification page.

import {
  changedSettings,
  comparisonBarFigure,
  formatParams,
  settingSnapshot,
} from "./classification-model.js";
import { clear, el, renderMetricCards, renderTable } from "./dom.js";
import { formatMetric, formatNumber } from "./format.js";

const PLOT_CONFIG = { responsive: true, displaylogo: false };

export function renderAlgorithmParameters(container, descriptionEl, algorithm) {
  clear(container);
  descriptionEl.textContent = algorithm.description || "";
  if (!algorithm.parameters || algorithm.parameters.length === 0) {
    container.appendChild(
      el("p", "This algorithm has no tunable hyperparameters.", { className: "subtitle" })
    );
    return;
  }

  for (const spec of algorithm.parameters) {
    const label = el("label", spec.label);
    if (spec.kind === "choice") {
      const select = el("select", "", { name: `param_${spec.name}`, "data-param-name": spec.name, "data-param-kind": spec.kind });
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

export function renderLastRun(entry) {
  const section = document.getElementById("latest-run-section");
  section.hidden = false;

  const r = entry.result;
  const m = r.metrics;
  document.getElementById("latest-run-heading").textContent =
    `2. Latest Run (#${entry.id}) — ${r.algorithm_label} (${r.validation.toUpperCase()})`;

  const cards = [
    { label: "Sensitivity (Recall)", value: formatMetric(m.sensitivity) },
    { label: "Specificity", value: formatMetric(m.specificity) },
    { label: "Precision", value: formatMetric(m.precision) },
    { label: "NPV", value: formatMetric(m.npv) },
    { label: "Accuracy", value: formatMetric(m.accuracy) },
    { label: "Positives / Total", value: `${r.n_positive} / ${r.n_total}` },
    { label: "Evaluated / Runtime", value: `${r.n_evaluated} (${r.elapsed_ms} ms)` },
  ];
  if (r.best_parameters) {
    cards.push({ label: "Best tuned params", value: formatParams(r.best_parameters) });
  }
  renderMetricCards(document.getElementById("latest-metrics"), cards);

  renderTable(
    document.getElementById("confusion-matrix"),
    ["Actual \\ Predicted", "Predicted Positive (1)", "Predicted Negative (0)"],
    [
      ["Actual Positive (1)", `TP = ${m.tp}`, `FN = ${m.fn}`],
      ["Actual Negative (0)", `FP = ${m.fp}`, `TN = ${m.tn}`],
    ]
  );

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

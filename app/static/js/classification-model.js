// Pure state, run-history comparison, and dark-bento Plotly bar figure builder for /classification.

const METRIC_KEYS = [
  { key: "sensitivity", label: "Sensitivity" },
  { key: "specificity", label: "Specificity" },
  { key: "precision", label: "Precision" },
  { key: "npv", label: "NPV" },
  { key: "accuracy", label: "Accuracy" },
];

const BAR_COLORS = [
  "#85b8ad", // muted sage-teal
  "#8faed1", // dusty steel-blue
  "#d18678", // dusty terracotta
  "#d4b483", // warm sandstone
  "#8bb4c6", // dusty sky
  "#ab9ec9", // muted slate-plum
];

export function parseTuningValues(text) {
  if (!text || !text.trim()) {
    return null;
  }
  const values = text
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean)
    .map((part) => Number(part));
  if (values.some((v) => Number.isNaN(v))) {
    throw new Error("Tuning values must be comma-separated numbers (e.g. 1, 3, 5, 7).");
  }
  return values.length ? values : null;
}

export function formatParams(params) {
  if (!params || Object.keys(params).length === 0) {
    return "—";
  }
  return Object.entries(params)
    .map(([k, v]) => `${k}=${v}`)
    .join(", ");
}

export function settingSnapshot(entry) {
  return {
    algorithm: entry.result.algorithm,
    validation: entry.result.validation,
    threshold: String(entry.result.threshold),
    scale: entry.request.scale ? "scaled" : "unscaled",
    imputer: entry.request.imputer_strategy,
    parameters: formatParams(entry.result.best_parameters || entry.result.parameters),
    features: entry.result.feature_codes.join(", "),
  };
}

export function changedSettings(entries) {
  const changed = new Set();
  if (entries.length < 2) {
    return changed;
  }
  const snapshots = entries.map(settingSnapshot);
  for (const key of Object.keys(snapshots[0])) {
    const distinct = new Set(snapshots.map((s) => s[key]));
    if (distinct.size > 1) {
      changed.add(key);
    }
  }
  return changed;
}

export function buildVerdict(entry, baselineEntry) {
  const r = entry.result;
  const m = r.metrics;
  const accPct = m.accuracy !== null ? (m.accuracy * 100).toFixed(1) : "—";
  const specPct = m.specificity !== null ? (m.specificity * 100).toFixed(0) : "0";
  const sensPct = m.sensitivity !== null ? (m.sensitivity * 100).toFixed(0) : "0";

  if (r.algorithm === "dummy") {
    return {
      badge: "Baseline Benchmark",
      warn: false,
      text:
        `Always predicts the majority class (${r.n_positive} of ${r.n_total} countries achieved a ≥${r.threshold} drop). ` +
        `This sets the ${accPct}% accuracy floor — notice specificity is ${specPct}% because it never flags a low-reduction country.`,
    };
  }

  const baseAcc = baselineEntry?.result?.metrics?.accuracy;
  if (baseAcc !== null && baseAcc !== undefined && m.accuracy !== null) {
    const deltaPts = (m.accuracy - baseAcc) * 100;
    const sign = deltaPts >= 0 ? "+" : "";
    const beats = deltaPts > 0.5;
    return {
      badge: beats ? `Beats Baseline (${sign}${deltaPts.toFixed(1)} pts)` : `Below Baseline (${sign}${deltaPts.toFixed(1)} pts)`,
      warn: !beats,
      text:
        `${r.algorithm_label} reaches ${accPct}% accuracy (${sign}${deltaPts.toFixed(1)} pts vs. Dummy baseline) ` +
        `with ${sensPct}% sensitivity and ${specPct}% specificity across ${r.n_evaluated} evaluated countries.`,
    };
  }

  return {
    badge: `${r.validation.toUpperCase()} Run`,
    warn: false,
    text: `${r.algorithm_label} achieved ${accPct}% accuracy (${sensPct}% sensitivity, ${specPct}% specificity) across ${r.n_evaluated} countries.`,
  };
}

export function comparisonBarFigure(entries) {
  if (!entries.length) {
    return null;
  }
  const xLabels = METRIC_KEYS.map((m) => m.label);
  const data = entries.map((entry, idx) => ({
    type: "bar",
    name: `#${entry.id} ${entry.result.algorithm.toUpperCase()} (${entry.result.validation})`,
    x: xLabels,
    y: METRIC_KEYS.map((m) => {
      const val = entry.result.metrics[m.key];
      return val === null || val === undefined ? 0 : Number(val.toFixed(4));
    }),
    text: METRIC_KEYS.map((m) => {
      const val = entry.result.metrics[m.key];
      return val === null || val === undefined ? "N/A" : val.toFixed(2);
    }),
    textposition: "outside",
    textfont: { color: "#d4d7e6", size: 11 },
    marker: {
      color: BAR_COLORS[idx % BAR_COLORS.length],
      line: { color: "rgba(15,15,20,0.5)", width: 1 },
    },
  }));

  return {
    data,
    layout: {
      title: {
        text: "Classification Metrics Across Selected Runs",
        font: { color: "#eef2f6", size: 15, family: "Plus Jakarta Sans, sans-serif" },
      },
      font: { color: "#9aa5b4", family: "Plus Jakarta Sans, sans-serif", size: 12 },
      paper_bgcolor: "#1d232c",
      plot_bgcolor: "#14181f",
      barmode: "group",
      bargap: 0.24,
      xaxis: {
        gridcolor: "rgba(214,224,236,0.05)",
        tickfont: { color: "#cfd7e3" },
      },
      yaxis: {
        title: { text: "Score (0–1)", font: { color: "#cfd7e3" } },
        range: [0, 1.16],
        gridcolor: "rgba(214,224,236,0.06)",
        tickfont: { color: "#9aa5b4" },
      },
      margin: { l: 58, r: 24, t: 54, b: 56 },
      legend: { orientation: "h", y: -0.22, font: { color: "#cfd7e3" } },
      hoverlabel: {
        bgcolor: "#1c222c",
        bordercolor: "rgba(214,224,236,0.18)",
        font: { color: "#eef2f6" },
      },
    },
  };
}

export class RunHistory {
  constructor() {
    this._entries = [];
    this._checked = new Set();
    this._nextId = 1;
  }

  add(request, result) {
    const entry = { id: this._nextId++, request, result };
    this._entries.push(entry);
    this._checked.add(entry.id);
    return entry;
  }

  toggle(id, checked) {
    if (checked) {
      this._checked.add(id);
    } else {
      this._checked.delete(id);
    }
  }

  clear() {
    this._entries = [];
    this._checked.clear();
    this._nextId = 1;
  }

  all() {
    return [...this._entries];
  }

  findBaseline() {
    return this._entries.find((e) => e.result.algorithm === "dummy") || null;
  }

  isChecked(id) {
    return this._checked.has(id);
  }

  checkedEntries() {
    return this._entries.filter((e) => this._checked.has(e.id));
  }
}

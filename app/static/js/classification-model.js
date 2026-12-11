// Pure state, run-history comparison, and Plotly bar figure builder for /classification.

const METRIC_KEYS = [
  { key: "sensitivity", label: "Sensitivity" },
  { key: "specificity", label: "Specificity" },
  { key: "precision", label: "Precision" },
  { key: "npv", label: "NPV" },
  { key: "accuracy", label: "Accuracy" },
];

const BAR_COLORS = [
  "#0f766e",
  "#d97706",
  "#2563eb",
  "#dc2626",
  "#7c3aed",
  "#059669",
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
    marker: { color: BAR_COLORS[idx % BAR_COLORS.length] },
  }));

  return {
    data,
    layout: {
      title: { text: "Classification Metrics Across Selected Runs" },
      barmode: "group",
      yaxis: { title: { text: "Score (0–1)" }, range: [0, 1.12] },
      template: "plotly_white",
      margin: { l: 55, r: 25, t: 55, b: 45 },
      legend: { orientation: "h", y: -0.2 },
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

  isChecked(id) {
    return this._checked.has(id);
  }

  checkedEntries() {
    return this._entries.filter((e) => this._checked.has(e.id));
  }
}

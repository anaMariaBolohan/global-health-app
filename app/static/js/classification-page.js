// Page controller wiring dynamic algorithm forms, presets, API calls, and RunHistory on /classification.

import { fetchAlgorithms, fetchIndicators, runClassification } from "./api-client.js";
import { RunHistory, parseTuningValues } from "./classification-model.js";
import {
  renderAlgorithmParameters,
  renderHistory,
  renderLastRun,
} from "./classification-view.js";
import { fillCheckboxes, fillSelect } from "./dom.js";

const history = new RunHistory();
const algorithmsByKey = new Map();

const PRESETS = {
  dummy: { algorithm: "dummy", validation: "loo", params: {} },
  knn5: { algorithm: "knn", validation: "loo", params: { n_neighbors: 5, weights: "uniform", metric: "euclidean" } },
  svm_linear: { algorithm: "svm", validation: "loo", params: { C: 1.0, kernel: "linear", gamma: "scale" } },
  svm_nested: { algorithm: "svm", validation: "nested", params: { C: 1.0, kernel: "rbf", gamma: "scale" } },
};

function showError(message) {
  const banner = document.getElementById("classification-error");
  banner.textContent = message;
  banner.hidden = false;
  document.getElementById("classification-status").textContent = "";
}

function clearError() {
  const banner = document.getElementById("classification-error");
  banner.hidden = true;
  banner.textContent = "";
}

function syncValidationVisibility() {
  const mode = document.getElementById("validation-select").value;
  document.getElementById("holdout-options").hidden = mode !== "holdout";
  document.getElementById("nested-options").hidden = mode !== "nested";
}

function syncAlgorithmUI() {
  const key = document.getElementById("algorithm-select").value;
  const algo = algorithmsByKey.get(key);
  if (!algo) {
    return;
  }
  renderAlgorithmParameters(
    document.getElementById("algorithm-params"),
    document.getElementById("algorithm-description"),
    algo
  );
  const tuningInput = document.getElementById("tuning-values-input");
  tuningInput.value = (algo.default_tuning_values || []).join(", ");
}

function readParameters(form) {
  const params = {};
  for (const field of form.querySelectorAll("[data-param-name]")) {
    const name = field.dataset.paramName;
    const kind = field.dataset.paramKind;
    if (kind === "int") {
      params[name] = Number.parseInt(field.value, 10);
    } else if (kind === "float") {
      params[name] = Number.parseFloat(field.value);
    } else {
      params[name] = field.value;
    }
  }
  return params;
}

function buildPayload(form) {
  const features = Array.from(
    form.querySelectorAll('input[name="feature"]:checked')
  ).map((el) => el.value);
  if (features.length === 0) {
    throw new Error("Select at least one baseline feature indicator.");
  }

  const validation = form.elements.validation.value;
  const payload = {
    algorithm: form.elements.algorithm.value,
    parameters: readParameters(form),
    feature_codes: features,
    threshold: Number(form.elements.threshold.value),
    imputer_strategy: form.elements.imputer_strategy.value,
    scale: form.elements.scale.checked,
    validation,
    test_size: Number(form.elements.test_size.value),
    random_state: Number.parseInt(form.elements.random_state.value, 10),
    stratify: form.elements.stratify.checked,
    inner_folds: Number.parseInt(form.elements.inner_folds.value, 10),
    scoring: form.elements.scoring.value,
  };

  if (validation === "nested") {
    payload.tuning_values = parseTuningValues(form.elements.tuning_values.value);
  }
  return payload;
}

function refreshHistory() {
  renderHistory(history, (id, checked) => {
    history.toggle(id, checked);
    refreshHistory();
  });
}

async function executeRun(payload) {
  const btn = document.getElementById("run-btn");
  const statusEl = document.getElementById("classification-status");
  clearError();
  btn.disabled = true;
  statusEl.textContent = "Training and evaluating classifier on server…";
  try {
    const result = await runClassification(payload);
    const entry = history.add(payload, result);
    renderLastRun(entry, history.findBaseline());
    refreshHistory();
    statusEl.textContent = `Completed run #${entry.id} (${result.algorithm_label}) in ${result.elapsed_ms} ms.`;
  } catch (err) {
    showError(err.message || "Classification request failed.");
  } finally {
    btn.disabled = false;
  }
}

async function applyPreset(presetKey, form) {
  const preset = PRESETS[presetKey];
  if (!preset) {
    return;
  }
  document.getElementById("algorithm-select").value = preset.algorithm;
  syncAlgorithmUI();
  document.getElementById("validation-select").value = preset.validation;
  syncValidationVisibility();

  for (const [paramName, paramValue] of Object.entries(preset.params)) {
    const field = form.querySelector(`[data-param-name="${paramName}"]`);
    if (field) {
      field.value = String(paramValue);
    }
  }
  await executeRun(buildPayload(form));
}

async function init() {
  const [algorithms, indicators] = await Promise.all([
    fetchAlgorithms(),
    fetchIndicators(),
  ]);

  for (const algo of algorithms) {
    algorithmsByKey.set(algo.key, algo);
  }

  const algoSelect = document.getElementById("algorithm-select");
  fillSelect(
    algoSelect,
    algorithms.map((a) => ({ value: a.key, label: a.label })),
    { selected: "dummy" }
  );

  const featuresBox = document.getElementById("features-box");
  const targetCode = featuresBox.dataset.targetIndicator;
  const defaultFeatures = new Set(
    (featuresBox.dataset.defaultFeatures || "").split(",").filter(Boolean)
  );
  const featureItems = indicators
    .filter((ind) => ind.code !== targetCode)
    .map((ind) => ({ value: ind.code, label: `${ind.name} (${ind.code})` }));
  fillCheckboxes(featuresBox, "feature", featureItems, defaultFeatures);

  algoSelect.addEventListener("change", syncAlgorithmUI);
  document
    .getElementById("validation-select")
    .addEventListener("change", syncValidationVisibility);

  document.getElementById("clear-history-btn").addEventListener("click", () => {
    history.clear();
    refreshHistory();
  });

  const form = document.getElementById("classification-form");
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    try {
      const payload = buildPayload(form);
      executeRun(payload);
    } catch (err) {
      showError(err.message || "Invalid form values.");
    }
  });

  const presetButtons = Array.from(document.querySelectorAll(".preset-btn"));
  for (const btn of presetButtons) {
    btn.addEventListener("click", () => {
      for (const other of presetButtons) {
        other.classList.remove("active");
      }
      btn.classList.add("active");
      applyPreset(btn.dataset.preset, form);
    });
  }

  syncAlgorithmUI();
  syncValidationVisibility();
  refreshHistory();

  // Run the majority-class baseline immediately so students have a benchmark in history.
  await executeRun(buildPayload(form));
}

init().catch((err) => showError(err.message || "Failed to initialize classification page."));

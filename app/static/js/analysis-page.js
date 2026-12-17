// Page controller orchestrating all three /analysis panels through a shared config map.

import {
  fetchCountries,
  fetchGroupComparison,
  fetchIndicators,
  fetchRelationship,
  fetchSubregions,
  fetchTrends,
} from "./api-client.js";
import {
  groupComparisonPresentation,
  relationshipPresentation,
  trendsPresentation,
} from "./analysis-model.js";
import { renderAnalysisResult, showError, showLoading } from "./analysis-view.js";
import { fillCheckboxes, fillSelect } from "./dom.js";

function checkedValues(form, name) {
  return Array.from(form.querySelectorAll(`input[name="${name}"]:checked`)).map((el) => el.value);
}

const ANALYSES = {
  groups: {
    read(form) {
      return {
        indicator: form.elements.indicator.value,
        groupBy: form.elements.group_by.value,
        groups: checkedValues(form, "group"),
        firstYear: Number(form.elements.first_year.value),
        lastYear: Number(form.elements.last_year.value),
      };
    },
    fetch: fetchGroupComparison,
    present: groupComparisonPresentation,
  },
  trends: {
    read(form) {
      return {
        indicator: form.elements.indicator.value,
        countries: checkedValues(form, "country"),
        firstYear: Number(form.elements.first_year.value),
        lastYear: Number(form.elements.last_year.value),
      };
    },
    fetch: fetchTrends,
    present: trendsPresentation,
  },
  relationship: {
    read(form) {
      return {
        x: form.elements.x.value,
        y: form.elements.y.value,
        control: form.elements.control.value,
        firstYear: Number(form.elements.first_year.value),
        lastYear: Number(form.elements.last_year.value),
      };
    },
    fetch: fetchRelationship,
    present: relationshipPresentation,
  },
};

const controllers = new Map();

async function runPanel(panel) {
  const key = panel.dataset.analysis;
  const spec = ANALYSES[key];
  const form = panel.querySelector("form");
  if (!spec || !form) {
    return;
  }
  const previous = controllers.get(key);
  if (previous) {
    previous.abort();
  }
  const controller = new AbortController();
  controllers.set(key, controller);

  showLoading(panel);
  try {
    const query = spec.read(form);
    const data = await spec.fetch(query, controller.signal);
    renderAnalysisResult(panel, spec.present(data), data.figure);
  } catch (err) {
    if (err.name === "AbortError") {
      return;
    }
    showError(panel, err.message || "Unable to compute analysis.");
  }
}

function populateGroupCheckboxes(panel, subregions, incomeGroups) {
  const form = panel.querySelector("form");
  const container = panel.querySelector("[data-groups-box]");
  const groupBy = form.elements.group_by.value;
  const names = groupBy === "income_group" ? incomeGroups : subregions;
  const items = names.map((name) => ({ value: name, label: name }));
  // Pre-select all subregions (or first 3 income groups) for an immediate valid comparison.
  const preselected = new Set(groupBy === "income_group" ? names.slice(0, 3) : names);
  fillCheckboxes(container, "group", items, preselected);
}

async function init() {
  const [indicators, subregions, countries] = await Promise.all([
    fetchIndicators(),
    fetchSubregions(),
    fetchCountries(),
  ]);

  const indicatorOptions = indicators.map((ind) => ({
    value: ind.code,
    label: `${ind.name} (${ind.code})`,
  }));

  for (const select of document.querySelectorAll('select[name="indicator"], select[name="x"], select[name="y"]')) {
    fillSelect(select, indicatorOptions, { selected: select.dataset.default || "" });
  }
  const controlSelect = document.querySelector('select[name="control"]');
  if (controlSelect) {
    fillSelect(controlSelect, indicatorOptions, {
      selected: controlSelect.dataset.default || "",
      includeBlank: "None (uncontrolled)",
    });
  }

  const groupsPanel = document.querySelector('[data-analysis="groups"]');
  if (groupsPanel) {
    const box = groupsPanel.querySelector("[data-groups-box]");
    const incomeGroups = (box.dataset.incomeGroups || "").split("|").filter(Boolean);
    populateGroupCheckboxes(groupsPanel, subregions, incomeGroups);
    groupsPanel.querySelector('select[name="group_by"]').addEventListener("change", () => {
      populateGroupCheckboxes(groupsPanel, subregions, incomeGroups);
    });
  }

  const trendsPanel = document.querySelector('[data-analysis="trends"]');
  if (trendsPanel) {
    const box = trendsPanel.querySelector("[data-countries-box]");
    const defaults = new Set((box.dataset.defaultCountries || "").split(",").filter(Boolean));
    const countryItems = countries.map((c) => ({
      value: c.iso3,
      label: `${c.name} (${c.iso3})`,
    }));
    fillCheckboxes(box, "country", countryItems, defaults);
  }

  const panels = Array.from(document.querySelectorAll("[data-analysis]"));
  for (const panel of panels) {
    panel.querySelector("form").addEventListener("submit", (event) => {
      event.preventDefault();
      runPanel(panel);
    });
  }

  const chapterPills = Array.from(document.querySelectorAll(".hero-pills .vita-pill"));
  for (const pill of chapterPills) {
    pill.addEventListener("click", () => {
      for (const other of chapterPills) {
        other.classList.remove("active");
      }
      pill.classList.add("active");
    });
  }

  await Promise.all(panels.map((panel) => runPanel(panel)));
}

init().catch((err) => {
  for (const panel of document.querySelectorAll("[data-analysis]")) {
    showError(panel, err.message || "Failed to initialize analysis page.");
  }
});

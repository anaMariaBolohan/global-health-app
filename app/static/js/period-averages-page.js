// Client-side controller for /period-averages: connects API client, model, and view.

import {
  fetchCountries,
  fetchIndicators,
  fetchPeriodAverages,
  fetchSubregions,
} from "./api-client.js";
import {
  ColorSlotRegistry,
  PERIOD_LENGTH_CHOICES,
  SEX_CHOICES,
  pickDefaultCountries,
  pickDefaultIndicator,
  toChartModel,
  toTableModel,
} from "./period-averages-model.js";
import { PeriodAveragesView } from "./period-averages-view.js";

class PeriodAveragesPageController {
  constructor(container) {
    this.view = new PeriodAveragesView(document);
    this.maxCountries = Number(container.dataset.maxCountries || 8);
    this.colorSlots = new ColorSlotRegistry(this.maxCountries);
    this.countries = [];
    this.selectedIso3s = [];
    this.pendingRequest = null;
    this.report = null;
  }

  currentQuery() {
    return {
      indicatorCode: this.view.indicatorSelect.value,
      countryIso3s: this.selectedIso3s,
      firstYear: Number(this.view.firstYearInput.value),
      lastYear: Number(this.view.lastYearInput.value),
      periodYears: Number(this.view.periodYearsSelect.value),
      sex: this.view.sexSelect.value,
    };
  }

  bindEvents() {
    this.view.indicatorSelect.addEventListener("change", () => this.refresh());
    this.view.periodYearsSelect.addEventListener("change", () => this.refresh());
    this.view.sexSelect.addEventListener("change", () => this.refresh());
    this.view.firstYearInput.addEventListener("change", () => this.refresh());
    this.view.lastYearInput.addEventListener("change", () => this.refresh());
    this.view.subregionSelect.addEventListener("change", () => this.loadCountriesAndRefresh());
  }

  handleCountryToggle(iso3, isChecked) {
    if (isChecked) {
      if (!this.selectedIso3s.includes(iso3) && this.selectedIso3s.length < this.maxCountries) {
        this.selectedIso3s = [...this.selectedIso3s, iso3];
      }
    } else {
      this.selectedIso3s = this.selectedIso3s.filter((code) => code !== iso3);
    }
    this.renderCountryList();
    this.refresh();
  }

  renderCountryList() {
    this.view.populateCountries(
      this.countries,
      this.selectedIso3s,
      this.maxCountries,
      (iso3, checked) => this.handleCountryToggle(iso3, checked),
    );
  }

  async loadCountriesAndRefresh() {
    const subregion = this.view.subregionSelect.value;
    this.view.showStatus("Loading countries…");
    try {
      this.countries = await fetchCountries({ subregion });
    } catch (error) {
      this.view.clearResults();
      this.view.showStatus(`Could not load countries: ${error.message}`, { isError: true });
      return;
    }

    this.selectedIso3s = pickDefaultCountries(this.countries, Math.min(5, this.maxCountries));
    this.renderCountryList();
    await this.refresh();
  }

  async refresh() {
    // Cancel any in-flight request so an older slower response never overwrites newer filters.
    this.pendingRequest?.abort();

    if (this.selectedIso3s.length === 0) {
      this.view.clearResults();
      this.view.showStatus("Choose at least one country.");
      return;
    }

    const request = new AbortController();
    this.pendingRequest = request;
    this.view.showStatus("Loading…");

    try {
      this.report = await fetchPeriodAverages(this.currentQuery(), request.signal);
    } catch (error) {
      if (error.name !== "AbortError") {
        this.view.clearResults();
        this.view.showStatus(`Could not load the data: ${error.message}`, { isError: true });
      }
      return;
    }

    this.colorSlots.sync(this.selectedIso3s);
    this.view.renderTable(toTableModel(this.report));
    this.view.renderChart(toChartModel(this.report, this.colorSlots));
    this.view.showStatus(
      `Showing ${this.report.indicator.name} across ${this.report.series.length} countries and ${this.report.periods.length} periods.`,
    );
  }

  async start() {
    this.view.populateSelect(
      this.view.periodYearsSelect,
      PERIOD_LENGTH_CHOICES,
      Number(document.getElementById("period-averages-app").dataset.periodYears || 5),
    );
    this.view.populateSelect(this.view.sexSelect, SEX_CHOICES, "BTSX");

    this.view.showStatus("Loading indicators and subregions…");
    try {
      const [indicators, subregions] = await Promise.all([
        fetchIndicators(),
        fetchSubregions(),
      ]);

      this.view.populateSelect(
        this.view.indicatorSelect,
        indicators.map((ind) => ({ value: ind.code, label: `${ind.name} [${ind.code}]` })),
        pickDefaultIndicator(indicators),
      );
      this.view.populateSelect(
        this.view.subregionSelect,
        [
          { value: "", label: "All Sub-Saharan Africa" },
          ...subregions.map((name) => ({ value: name, label: name })),
        ],
        "",
      );
    } catch (error) {
      this.view.showStatus(`Could not initialize filters: ${error.message}`, { isError: true });
      return;
    }

    this.bindEvents();
    await this.loadCountriesAndRefresh();
  }
}

const appRoot = document.getElementById("period-averages-app");
if (appRoot) {
  const controller = new PeriodAveragesPageController(appRoot);
  controller.start();
}

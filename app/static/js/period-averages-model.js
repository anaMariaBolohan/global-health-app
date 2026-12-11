// Client-side model layer for /period-averages: pure rules and data reshaping.
// Contains no DOM references and makes no network requests.

export const DEFAULT_INDICATOR_CODE = "MALARIA_EST_INCIDENCE";
export const PREFERRED_SSA_COUNTRIES = ["NGA", "COD", "KEN", "GHA", "UGA"];
export const PERIOD_LENGTH_CHOICES = [
  { value: 3, label: "3-year periods" },
  { value: 5, label: "5-year periods" },
  { value: 10, label: "10-year periods" },
];
export const SEX_CHOICES = [
  { value: "BTSX", label: "BTSX — Both sexes" },
  { value: "MLE", label: "MLE — Male" },
  { value: "FMLE", label: "FMLE — Female" },
];

/**
 * Keeps a stable chart color slot (1..capacity) assigned to each selected country
 * so adding or removing another country never repaints existing lines.
 */
export class ColorSlotRegistry {
  constructor(capacity = 8) {
    this.capacity = capacity;
    this.slots = new Map();
  }

  sync(selectedIso3s) {
    const active = new Set(selectedIso3s);
    for (const iso3 of [...this.slots.keys()]) {
      if (!active.has(iso3)) {
        this.slots.delete(iso3);
      }
    }
    const used = new Set(this.slots.values());
    for (const iso3 of selectedIso3s) {
      if (this.slots.has(iso3)) {
        continue;
      }
      for (let slot = 1; slot <= this.capacity; slot += 1) {
        if (!used.has(slot)) {
          this.slots.set(iso3, slot);
          used.add(slot);
          break;
        }
      }
    }
  }

  slotOf(iso3) {
    return this.slots.get(iso3) ?? 1;
  }
}

export function pickDefaultIndicator(indicators) {
  const match = indicators.find((item) => item.code === DEFAULT_INDICATOR_CODE);
  return match ? match.code : indicators[0]?.code ?? "";
}

export function pickDefaultCountries(countries, maxCount = 5) {
  const available = new Set(countries.map((c) => c.iso3));
  const preferred = PREFERRED_SSA_COUNTRIES.filter((iso3) => available.has(iso3));
  if (preferred.length > 0) {
    return preferred.slice(0, maxCount);
  }
  return countries.slice(0, maxCount).map((c) => c.iso3);
}

export function axisTitle(indicator) {
  return indicator.unit ? `${indicator.name} (${indicator.unit})` : indicator.name;
}

export function toTableModel(report) {
  return {
    headers: ["Country", ...report.periods.map((period) => period.label)],
    rows: report.series.map((series) => ({
      countryLabel: `${series.country_name} (${series.country_iso3})`,
      cells: series.averages,
    })),
  };
}

export function toChartModel(report, colorSlots) {
  return {
    labels: report.periods.map((period) => period.label),
    yTitle: axisTitle(report.indicator),
    lines: report.series.map((series) => ({
      label: series.country_name,
      values: series.averages,
      colorSlot: colorSlots.slotOf(series.country_iso3),
    })),
  };
}

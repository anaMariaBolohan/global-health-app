// Pure data transformations for the /analysis page (zero DOM, zero fetch).

import { formatCi, formatNumber, formatPValue, formatSigned } from "./format.js";

export function groupComparisonPresentation(data) {
  const cards = [
    { label: "Statistical test", value: data.test.name },
    { label: "Test statistic", value: formatNumber(data.test.statistic, 2) },
    { label: "p-value", value: formatPValue(data.test.p_value) },
    { label: "Period", value: `${data.first_year}–${data.last_year}` },
  ];
  const headers = ["Group", "Countries (n)", "Mean", "Median"];
  const rows = data.groups.map((g) => [
    g.group,
    String(g.n),
    formatNumber(g.mean, 2),
    formatNumber(g.median, 2),
  ]);
  const status = `Compared ${data.groups.length} groups by ${data.group_by} for ${data.indicator.name}.`;
  return { cards, headers, rows, status };
}

export function trendsPresentation(data) {
  const cards = [
    { label: "Countries fitted", value: String(data.trends.length) },
    { label: "Skipped (< 3 years)", value: String(data.skipped.length) },
    { label: "Period", value: `${data.first_year}–${data.last_year}` },
  ];
  const headers = ["Country", "Years (n)", "Slope / year", "95% CI"];
  const rows = data.trends.map((t) => [
    `${t.country_name} (${t.country_iso3})`,
    String(t.n),
    formatSigned(t.slope.value, 2),
    formatCi(t.slope, 2),
  ]);
  const skippedNote = data.skipped.length
    ? ` Skipped (<3 years of data): ${data.skipped.join(", ")}.`
    : "";
  const status = `Fitted OLS trends for ${data.trends.length} countries on ${data.indicator.name}.${skippedNote}`;
  return { cards, headers, rows, status };
}

export function relationshipPresentation(data) {
  const xLabel = data.x_is_log10 ? `log10(${data.x_indicator.name})` : data.x_indicator.name;
  const cards = [
    { label: "Countries (n)", value: String(data.n) },
    { label: "Pearson r", value: `${formatNumber(data.pearson_r, 3)} (p ${formatPValue(data.pearson_p)})` },
    { label: "Spearman ρ", value: `${formatNumber(data.spearman_rho, 3)} (p ${formatPValue(data.spearman_p)})` },
    { label: "OLS slope", value: formatSigned(data.slope.value, 2) },
  ];
  const headers = ["Model", "Predictor", "Slope", "95% CI"];
  const rows = [
    ["Uncontrolled (Y ~ X)", xLabel, formatSigned(data.slope.value, 2), formatCi(data.slope, 2)],
  ];
  if (data.controlled_slope && data.control_indicator) {
    const ctrlName = data.control_is_log10
      ? `log10(${data.control_indicator.name})`
      : data.control_indicator.name;
    rows.push([
      `Controlled (Y ~ X + ${ctrlName})`,
      xLabel,
      formatSigned(data.controlled_slope.value, 2),
      formatCi(data.controlled_slope, 2),
    ]);
  }
  const status = `${data.y_indicator.name} vs. ${xLabel} across ${data.n} Sub-Saharan African countries (${data.first_year}–${data.last_year}).`;
  return { cards, headers, rows, status };
}

// Pure data transformations & plain-English takeaways for /analysis (zero DOM, zero fetch).

import { formatCi, formatNumber, formatPValue, formatSigned } from "./format.js";

export function groupComparisonPresentation(data) {
  const sortedByMedian = [...data.groups].sort((a, b) => b.median - a.median);
  const highest = sortedByMedian[0];
  const lowest = sortedByMedian[sortedByMedian.length - 1];
  const significant = data.test.p_value < 0.05;

  const takeaway =
    `${highest.group} has the highest median (${formatNumber(highest.median, 1)}), ` +
    `while ${lowest.group} is lowest (${formatNumber(lowest.median, 1)}). ` +
    `${data.test.name} = ${formatNumber(data.test.statistic, 2)} (p ${formatPValue(data.test.p_value)}) ` +
    (significant
      ? "indicates a statistically detectable gap across these groups."
      : "does not show a statistically clear separation at the 5% level.");

  const cards = [
    { label: "Statistical test", value: data.test.name },
    { label: "Test statistic", value: formatNumber(data.test.statistic, 2) },
    { label: "p-value", value: formatPValue(data.test.p_value) },
    { label: "Window", value: `${data.first_year}–${data.last_year}` },
  ];
  const headers = ["Group", "Countries (n)", "Mean", "Median"];
  const rows = data.groups.map((g) => [
    g.group,
    String(g.n),
    formatNumber(g.mean, 2),
    formatNumber(g.median, 2),
  ]);
  const status = `Compared ${data.groups.length} groups by ${data.group_by} for ${data.indicator.name}.`;
  return { takeaway, takeawayWarm: !significant, cards, headers, rows, status };
}

export function trendsPresentation(data) {
  const clearCount = data.trends.filter(
    (t) => t.slope.ci_low > 0 || t.slope.ci_high < 0
  ).length;
  const fastestDrop = [...data.trends].sort((a, b) => a.slope.value - b.slope.value)[0];
  const uncertain = data.trends
    .filter((t) => t.slope.ci_low <= 0 && t.slope.ci_high >= 0)
    .map((t) => t.country_name);

  let takeaway = "";
  if (fastestDrop) {
    takeaway =
      `${fastestDrop.country_name} changed fastest at ${formatSigned(fastestDrop.slope.value, 2)} / year ` +
      `(95% CI ${formatCi(fastestDrop.slope, 2)}). ` +
      `${clearCount} of ${data.trends.length} countries show a clear direction whose 95% CI does not cross zero.`;
    if (uncertain.length) {
      takeaway += ` Uncertain linear trend: ${uncertain.join(", ")}.`;
    }
  }

  const cards = [
    { label: "Countries fitted", value: String(data.trends.length) },
    { label: "Clear direction", value: `${clearCount} / ${data.trends.length}` },
    { label: "Skipped (< 3 yrs)", value: String(data.skipped.length) },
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
  return { takeaway, takeawayWarm: uncertain.length > 0, cards, headers, rows, status };
}

export function relationshipPresentation(data) {
  const xLabel = data.x_is_log10 ? `log10(${data.x_indicator.name})` : data.x_indicator.name;
  const absR = Math.abs(data.pearson_r);
  const strength =
    absR >= 0.6 ? "Strong" : absR >= 0.35 ? "Moderate" : absR >= 0.15 ? "Weak" : "Very weak / flat";
  const direction = data.pearson_r >= 0 ? "positive" : "negative";

  let takeaway =
    `${strength} ${direction} linear link across ${data.n} countries ` +
    `(Pearson r = ${formatNumber(data.pearson_r, 3)}, p ${formatPValue(data.pearson_p)}; ` +
    `Spearman ρ = ${formatNumber(data.spearman_rho, 3)}).`;

  if (data.controlled_slope && data.control_indicator) {
    const ctrlName = data.control_is_log10
      ? `log10(${data.control_indicator.name})`
      : data.control_indicator.name;
    takeaway +=
      ` Adjusting for ${ctrlName} shifts the slope from ${formatSigned(data.slope.value, 2)} ` +
      `to ${formatSigned(data.controlled_slope.value, 2)}.`;
  }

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
  return { takeaway, takeawayWarm: data.pearson_p >= 0.05, cards, headers, rows, status };
}

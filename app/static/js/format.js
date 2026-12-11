// Pure numeric and statistical string formatting helpers.

export function formatNumber(value, digits = 2) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "—";
  }
  return Number(value).toFixed(digits);
}

export function formatSigned(value, digits = 2) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "—";
  }
  const num = Number(value);
  const sign = num > 0 ? "+" : "";
  return `${sign}${num.toFixed(digits)}`;
}

export function formatPValue(p) {
  if (p === null || p === undefined || Number.isNaN(Number(p))) {
    return "—";
  }
  const num = Number(p);
  if (num < 0.001) {
    return "< 0.001";
  }
  return num.toFixed(3);
}

export function formatCi(slope, digits = 2) {
  if (!slope) {
    return "—";
  }
  return `[${formatNumber(slope.ci_low, digits)}, ${formatNumber(slope.ci_high, digits)}]`;
}

export function formatMetric(value, digits = 3) {
  if (value === null || value === undefined || Number.isNaN(Number(value))) {
    return "N/A";
  }
  return Number(value).toFixed(digits);
}

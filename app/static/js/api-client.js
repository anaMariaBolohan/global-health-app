// Client-side data access layer: the ONLY browser module that calls fetch().

const API_ROOT = "/api";

export class ApiError extends Error {
  constructor(status, message) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

async function extractErrorDetail(response) {
  try {
    const body = await response.json();
    if (typeof body?.detail === "string") {
      return body.detail;
    }
    if (Array.isArray(body?.detail) && body.detail.length > 0) {
      return body.detail.map((item) => item.msg || JSON.stringify(item)).join("; ");
    }
  } catch {
    // Response was not JSON; fall back to HTTP status text.
  }
  return `HTTP ${response.status} ${response.statusText}`.trim();
}

export async function getJson(path, params = new URLSearchParams(), signal) {
  const query = params.toString();
  const url = query ? `${API_ROOT}${path}?${query}` : `${API_ROOT}${path}`;
  const response = await fetch(url, {
    headers: { Accept: "application/json" },
    signal,
  });
  if (!response.ok) {
    throw new ApiError(response.status, await extractErrorDetail(response));
  }
  return response.json();
}

export async function postJson(path, payload, signal) {
  const response = await fetch(`${API_ROOT}${path}`, {
    method: "POST",
    headers: {
      Accept: "application/json",
      "Content-Type": "application/json",
    },
    body: JSON.stringify(payload),
    signal,
  });
  if (!response.ok) {
    throw new ApiError(response.status, await extractErrorDetail(response));
  }
  return response.json();
}

export function fetchRegions(signal) {
  return getJson("/regions", new URLSearchParams(), signal);
}

export function fetchSubregions(signal) {
  return getJson("/subregions", new URLSearchParams(), signal);
}

export function fetchCountries({ region = "", subregion = "" } = {}, signal) {
  const params = new URLSearchParams();
  if (region) {
    params.set("region", region);
  }
  if (subregion) {
    params.set("subregion", subregion);
  }
  return getJson("/countries", params, signal);
}

export function fetchIndicators(signal) {
  return getJson("/indicators", new URLSearchParams(), signal);
}

export function fetchIndicatorDetail(code, signal) {
  return getJson(`/indicators/${encodeURIComponent(code)}`, new URLSearchParams(), signal);
}

export function fetchPeriodAverages(query, signal) {
  const params = new URLSearchParams({
    first_year: String(query.firstYear),
    last_year: String(query.lastYear),
    period_years: String(query.periodYears),
    sex: query.sex || "BTSX",
  });
  for (const iso3 of query.countryIso3s) {
    params.append("country", iso3);
  }
  const encodedCode = encodeURIComponent(query.indicatorCode);
  return getJson(`/indicators/${encodedCode}/period-averages`, params, signal);
}

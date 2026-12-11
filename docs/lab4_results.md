# Lab 4 — REST API Verification, Client-Side Rendering & Results

**Project Topic:** Malaria in Sub-Saharan Africa: Incidence Trends, Intervention Coverage, and Socio-Economic Determinants  
**Automated Tests Verified:** `53 passed` (`python -m pytest`)  
**OpenAPI Documentation:** `http://127.0.0.1:8000/api/docs` (schema at `/api/openapi.json`; HTML pages excluded via `include_in_schema=False`)

---

## 1. REST API Requests, Responses and Status Code Verification

### 1.1 Reference Lookup Endpoints (`200 OK`)
* `GET /api/regions` → `200 OK`
  ```json
  ["Sub-Saharan Africa"]
  ```
* `GET /api/subregions` → `200 OK`
  ```json
  ["Central Africa", "East Africa", "Southern Africa", "West Africa"]
  ```
* `GET /api/indicators/MALARIA_EST_INCIDENCE` → `200 OK`
  ```json
  {
    "code": "MALARIA_EST_INCIDENCE",
    "name": "Malaria incidence (estimate)",
    "unit": "cases per 1,000 population at risk per year",
    "category": "burden",
    "description": "WHO modeled malaria incidence per 1,000 population at risk (SDG 3.3.3), with 95% uncertainty interval (value_low, value_high)."
  }
  ```

### 1.2 Per-Period Indicator Averages (`200 OK`)
* **Request:** `GET /api/indicators/MALARIA_EST_INCIDENCE/period-averages?country=NGA&country=KEN&country=GHA&first_year=2000&last_year=2024&period_years=5`
* **Status:** `200 OK`
* **Response:**
  ```json
  {
    "indicator": {
      "code": "MALARIA_EST_INCIDENCE",
      "name": "Malaria incidence (estimate)",
      "unit": "cases per 1,000 population at risk per year",
      "category": "burden",
      "description": "WHO modeled malaria incidence per 1,000 population at risk (SDG 3.3.3), with 95% uncertainty interval (value_low, value_high)."
    },
    "periods": [
      {"start": 2000, "end": 2004, "label": "2000–2004"},
      {"start": 2005, "end": 2009, "label": "2005–2009"},
      {"start": 2010, "end": 2014, "label": "2010–2014"},
      {"start": 2015, "end": 2019, "label": "2015–2019"},
      {"start": 2020, "end": 2024, "label": "2020–2024"}
    ],
    "series": [
      {"country_iso3": "GHA", "country_name": "Ghana", "averages": [387.96, 319.18, 353.4, 235.03, 206.71]},
      {"country_iso3": "KEN", "country_name": "Kenya", "averages": [219.12, 103.33, 83.39, 76.35, 80.74]},
      {"country_iso3": "NGA", "country_name": "Nigeria", "averages": [390.05, 397.41, 320.92, 288.34, 299.18]}
    ]
  }
  ```
* **Epidemiological note:** Ghana achieved a steady reduction from `387.96` (`2000–2004`) to `206.71` (`2020–2024`), while both Kenya (`76.35 → 80.74`) and Nigeria (`288.34 → 299.18`) experienced post-2019 stalling/rebound consistent with recent WHO World Malaria Reports. All averages are serialized as JSON numbers (`float`), rounded `ROUND_HALF_UP` to 2 decimals, with `null` marking periods that lack observations (so Chart.js renders honest gaps via `spanGaps: false`).

### 1.3 Error Status Codes (`404` & `422`)
* `GET /api/indicators/UNKNOWN_CODE/period-averages?country=NGA` → **`404 Not Found`**  
  `{"detail": "unknown indicator 'UNKNOWN_CODE'"}`
* `GET /api/indicators/MALARIA_EST_INCIDENCE/period-averages?country=NGA&first_year=2024&last_year=2000` → **`422 Unprocessable Content`**  
  `{"detail": "first_year 2024 is after last_year 2000"}`
* `GET /api/indicators/MALARIA_EST_INCIDENCE/period-averages?period_years=0` → **`422 Unprocessable Content`** (rejected by FastAPI query validation before reaching the service).

---

## 2. Client-Side Rendering vs. Server-Side Rendering Comparison

### Browser Screenshots (place in `docs/img/`)
1. **Client-side rendered `/period-averages` page with Chart.js line chart and table:**  
   ![Period averages CSR view](img/lab4_period_averages.png)
2. **Browser DevTools Network tab showing `fetch()` JSON calls without page reload:**  
   ![DevTools Network tab](img/lab4_devtools_network.png)
3. **Interactive OpenAPI Swagger UI at `/api/docs`:**  
   ![OpenAPI Swagger UI](img/lab4_openapi_docs.png)

### Side-by-Side Comparison Observed in This Application

| Dimension | Lab 3 — SSR (`GET /`) | Lab 4 — CSR (`GET /period-averages`) |
|---|---|---|
| Initial response | Full HTML table populated from PostgreSQL via Jinja2 | Empty HTML shell (`period_averages.html`, zero DB queries) + 4 ES modules |
| Filter change | Full page reload (`GET /?country=NGA&...`) | `fetch()` call to `/api/indicators/{code}/period-averages` returning JSON only; DOM table and Chart.js canvas update in place |
| Concurrency safety | Browser cancels previous navigation natively | `AbortController` in `period-averages-page.js` aborts outdated `fetch()` requests so stale responses cannot overwrite newer filters |
| XSS defense | Jinja2 HTML autoescaping | Strict `textContent` assignment in `period-averages-view.js` (never `innerHTML`) |
| API reusability | HTML-only | OpenAPI-documented JSON endpoints reusable by notebooks, dashboards, and Lab 5 analyses |

---

## 3. Why DTOs Are Separate From Domain Types and ORM Models

In `app/controllers/api/schemas.py`, every JSON response is built via a Pydantic DTO (`CountryResponse`, `IndicatorResponse`, `IndicatorDetailResponse`, `PeriodResponse`, `CountrySeriesResponse`, `PeriodAveragesResponse`) rather than returning SQLAlchemy models or `app/domain.py` dataclasses directly:

1. **Stable public API contract:** Renaming an internal column or domain attribute requires updating only `from_domain()`, keeping JSON clients unbroken.
2. **Controlled numeric representation:** Python `Decimal` values in `CountrySeries.averages` are explicitly converted via `_to_number()` to JSON numbers (`390.05` instead of `"390.05"`), which Chart.js requires for plotting.
3. **Minimal exposure:** Internal fields such as `observation_id`, `indicator_id`, and `observation_count` remain on the server and are never leaked in public JSON payloads.

---

## 4. Test Verification Summary

Running `python -m pytest -v` executes **53 tests** across all layers (`test_architecture.py`, Lab 2 ETL, Lab 3 SSR, and all 5 Lab 4 test modules: `test_reference_data_api.py`, `test_period_average_service.py`, `test_period_average_repository.py`, `test_period_average_api.py`, `test_period_average_page_controller.py`) — **all 53 passing in `0.62s`**.

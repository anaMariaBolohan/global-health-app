# Lab 3 — Results, Architecture Verification and Screenshots

**Project Topic:** Malaria in Sub-Saharan Africa: Incidence Trends, Intervention Coverage, and Socio-Economic Determinants  
**Application stack:** FastAPI (SSR), Jinja2 + Pico CSS, SQLAlchemy 2.0, PostgreSQL 18.6, pytest (`34/34` passing)

---

## 1. Task 3.1 — Running the Application, Screenshots and Request Call Chain

The application is started from the project root with:
```bash
uvicorn app.main:app --reload
```
and served at `http://127.0.0.1:8000`.

### Screenshots (saved in `docs/img/`)
1. **Filter combination 1 — Nigeria (`NGA`), `MALARIA_EST_INCIDENCE`, years `2015–2024`:**  
   URL: `http://127.0.0.1:8000/?country=NGA&indicator=MALARIA_EST_INCIDENCE&year_from=2015&year_to=2024`  
   ![Filter combination 1: Nigeria malaria incidence 2015-2024](img/filter_nigeria_incidence.png)

2. **Filter combination 2 — Region `Sub-Saharan Africa`, Page 2 (Task 3.2 pagination check):**  
   URL: `http://127.0.0.1:8000/?region=Sub-Saharan+Africa&page=2`  
   ![Filter combination 2: Region Sub-Saharan Africa page 2](img/filter_region_page2.png)

3. **Action result page — `Transform & load data from local JSON/CSV files` (`POST /actions/load`):**  
   URL: `http://127.0.0.1:8000/actions/load`  
   ![Action result page: Transform & Load](img/action_load_result.png)

### Exact Request URL and Call Chain (Screenshot 1)
* **Request:** `GET http://127.0.0.1:8000/?country=NGA&indicator=MALARIA_EST_INCIDENCE&year_from=2015&year_to=2024`
* **Full call chain across layers (dependencies point strictly downward):**
  1. **Router & dependency parsing (Presentation):** FastAPI routes `GET /` to `app.controllers.observation_controller.show_observations()`.
     * `Depends(observation_criteria)` calls `observation_criteria(country="NGA", indicator="MALARIA_EST_INCIDENCE", region=None, sex=None, year_from="2015", year_to="2024")`, converting query strings with `blank_to_none()`, `to_sex_or_none()`, and `to_int_or_none()` into an immutable `ObservationCriteria(country_iso3="NGA", indicator_code="MALARIA_EST_INCIDENCE", year_from=2015, year_to=2024)`.
     * `Depends(get_observation_service)` (in `app/dependencies.py`) injects a request-scoped PostgreSQL `Session` from `get_db()` into `ObservationRepository(session)` and wraps it in `ObservationService(repository)`.
  2. **Service layer (Business rules):** `show_observations()` calls:
     * `ObservationService.get_page(criteria, number=1)` → validates `number >= 1`, computes `limit=25, offset=0`, and returns an `ObservationPage` containing the rows plus `total_pages`, `has_previous`, and `has_next`.
     * `ObservationService.get_filter_options()` → builds `FilterOptions(countries, indicators, regions, sexes)`.
  3. **Data access layer (Repository):**
     * `ObservationRepository.find(criteria, limit=25, offset=0)` builds `_matching_observations(criteria)` with parameterized `WHERE` predicates (`Country.iso3 == 'NGA'`, `Indicator.code == 'MALARIA_EST_INCIDENCE'`, `Observation.year >= 2015`, `Observation.year <= 2024`), orders deterministically by `_STABLE_ORDER`, and maps rows into immutable `ObservationListItem` dataclasses.
     * `ObservationRepository.count(criteria)` returns `10` matching rows (`2015–2024`).
     * `ObservationRepository.list_countries()`, `list_indicators()`, and `list_regions()` populate the drop-down lists.
  4. **View (Jinja2 template):** `show_observations()` passes `observations`, `criteria`, `options`, `previous_url`, and `next_url` to `app/templates/observations.html` (which extends `app/templates/base.html`) and returns complete server-rendered HTML with autoescaping enabled.

---

## 2. Task 3.2 (Demonstration) — Tracing the `region` Filter Through Every Layer

1. **HTML Form Field (`app/templates/observations.html`):**  
   Inside `<form method="get" action="/">`, the Region drop-down `<select name="region">` lists `<option value="">All regions</option>` followed by every `Option` in `options.regions`. When the page reloads, `{% if option.value == criteria.region %}selected{% endif %}` keeps the user's chosen region selected.
2. **Query Parameter Parsing (`app/controllers/observation_controller.py`):**  
   Submitting the form sends `GET /?region=Sub-Saharan+Africa`. FastAPI injects `region="Sub-Saharan Africa"` into `observation_criteria()`, which passes it through `blank_to_none(region)` so an untouched empty field (`region=""`) becomes `None` instead of filtering for an empty string.
3. **Immutable Domain Object (`app/domain.py`):**  
   `observation_criteria()` returns `ObservationCriteria(region="Sub-Saharan Africa", ...)`. Because `ObservationCriteria` is `@dataclass(frozen=True)`, neither the service nor the repository can mutate it.
4. **Parameterized SQL Predicate (`app/repositories/observation_repository.py`):**  
   `_conditions(criteria)` checks `if criteria.region is not None:` and appends `Country.region == criteria.region`. SQLAlchemy sends `"Sub-Saharan Africa"` as a bound query parameter (preventing SQL injection) on the `JOIN country` query used by both `find()` and `count()`.
5. **Drop-Down Population (`FilterOptions.regions`):**  
   `ObservationService.get_filter_options()` calls `ObservationRepository.list_regions()`, which runs `SELECT DISTINCT country.region FROM country WHERE region IS NOT NULL ORDER BY region` and returns `[Option(value="Sub-Saharan Africa", label="Sub-Saharan Africa")]` for the database's 48 SSF economies.
6. **Pagination Preservation (`GET /?region=Sub-Saharan+Africa&page=2`):**  
   In `show_observations()`, `page_url(number)` calls `request.url.include_query_params(page=number)`. Clicking **Next** navigates to `/?region=Sub-Saharan+Africa&page=2` (page 2 of 347 for 8,668 rows at 25 rows/page), keeping `region=Sub-Saharan+Africa` in the URL and selected in the form.

---

## 3. Task 3.3 — Adding the `sex` Filter Through All Layers

The `sex` filter was wired cleanly across every layer without breaking the dependency rule:
* **Domain (`app/domain.py`):** Added `sex: Sex | None = None` to `ObservationCriteria` and `sexes: list[Option]` to `FilterOptions`.
* **Repository (`app/repositories/observation_repository.py`):** Added `if criteria.sex is not None: conditions.append(Observation.sex == criteria.sex.value)` in `_conditions()`.
* **Service (`app/services/observation_service.py`):** Populated `FilterOptions.sexes` from all three members of `app.models.Sex` (`BTSX`, `MLE`, `FMLE`).
* **Controller & Form Parsing (`app/controllers/form_fields.py`, `observation_controller.py`):** Added `to_sex_or_none()` (case-insensitive; ignores blank or unknown codes such as `?sex=UNKNOWN` instead of failing with HTTP 422) and `sex: str | None = None` to `observation_criteria()`.
* **View (`app/templates/observations.html`):** Added `<select name="sex">` displaying all three `Sex` enum codes and preserving the active selection.
* **Tests added (one per layer, all passing):**
  * Service: `tests/test_observation_service.py::test_get_page_forwards_sex_filter_to_repository`
  * Repository: `tests/test_observation_repository.py::test_find_filters_by_sex` (returns only rows matching the requested `Sex`)
  * Controller: `tests/test_observation_controller.py::test_sex_filter_shows_exact_matching_row_and_ignores_unknown_code` (`GET /?sex=MLE&country=ROU` returns **exactly 1 row**; `GET /?sex=UNKNOWN` returns HTTP 200 with all 9 seeded rows)

---

## 4. Task 3.4 — Automated Architecture Dependency Check (`tests/test_architecture.py`)

`tests/test_architecture.py` parses every Python file in `app/domain.py`, `app/repositories/`, and `app/services/` with Python's `ast` module and fails if any file imports `fastapi`, `app.controllers`, or `app.dependencies` (or if `domain`/`repositories` import `app.services`).

### Proof of Failure With an Intentional Forbidden Import
Temporarily adding `import fastapi` to `app/domain.py` and running `python -m pytest tests/test_architecture.py -v` immediately failed:

```text
tests/test_architecture.py::test_lower_layers_never_import_presentation_or_fastapi FAILED [ 50%]
tests/test_architecture.py::test_domain_and_repositories_never_import_services PASSED [100%]

=================================== FAILURES ===================================
____________ test_lower_layers_never_import_presentation_or_fastapi ____________
>       assert not violations, "Dependency rule violated:\n" + "\n".join(violations)
E       AssertionError: Dependency rule violated:
E         app/domain.py imports forbidden module 'fastapi'
E       assert not ["app/domain.py imports forbidden module 'fastapi'"]

FAILED tests/test_architecture.py::test_lower_layers_never_import_presentation_or_fastapi
==================== 1 failed, 1 passed, 1 warning in 0.11s ====================
```

### Full Test Suite Verification After Removing the Forbidden Import
Running `python -m pytest -v` from the project root passes all **34 tests** across all layers (`test_architecture.py`, `test_etl.py`, `test_etl_service.py`, `test_etl_controller.py`, `test_observation_service.py`, `test_observation_repository.py`, `test_observation_controller.py`) in `0.71s`:

```text
======================== 34 passed, 1 warning in 0.71s =========================
```

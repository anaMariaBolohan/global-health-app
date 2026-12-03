# Lab 2 — AI Prompts Log

Every prompt used to design, generate, or refine code for Lab 2 is recorded below in chronological order, together with the resulting files, commits, and manual verifications/adjustments.

## Prompt 1 – Raw data extractors (WHO GHO, World Bank, Our World in Data)
- Tool and model: Antigravity (Gemini 4 Neon)
- Date: 2026-12-02
- Prompt: "Implement Lab 2 step by step for my Malaria in Sub-Saharan Africa project. Start with the raw data extractors (`etl/extract_who.py`, `etl/extract_worldbank.py`, `etl/extract_owid.py`) that cache responses under `data/raw/who/`, `data/raw/worldbank/`, and `data/raw/owid/`, validate response envelopes (`WhoApiError`, `WorldBankApiError`, `OwidApiError`), return `(path, url)`, and provide `*_for_year()` variants."
- Result: Created `etl/extract_who.py`, `etl/extract_worldbank.py`, `etl/extract_owid.py`, and initialized `docs/prompts/lab2.md` (commit `a7b1da7` — `Lab 2: raw data extractors (WHO, World Bank, OWID)`).
- Your changes: Added exponential-backoff retry handling for intermittent WHO GHO 503 responses and switched World Bank pagination from `per_page=20000` to `per_page=1000` after observing a read timeout on `SH.MLR.INCD.P3` during live endpoint testing.

## Prompt 2 – Raw-to-DB transform modules
- Tool and model: Antigravity (Gemini 4 Neon)
- Date: 2026-12-02
- Prompt: "Create `etl/json_types.py`, `etl/transform_who.py`, `etl/transform_worldbank.py`, and `etl/transform_owid.py` to normalize all cached raw files to `(country_iso3, indicator_code, year, sex, value, value_low, value_high)`. Include World Bank country transformation filtering to region `SSF` (48 countries) with UN geoscheme `subregion` mapping."
- Result: Created `etl/json_types.py`, `etl/transform_who.py`, `etl/transform_worldbank.py`, and `etl/transform_owid.py` (commit `54a3538` — `Lab 2: raw-to-DB transform modules`).
- Your changes: Verified that all 48 World Bank `SSF` economies (including Sudan and Somalia) have an explicit `subregion` entry in `SSF_SUBREGION_MAP` and guarded against Namibia's `iso2Code="NA"` being misinterpreted as missing.

## Prompt 3 – Raw data exploration notebook (Task 2.1)
- Tool and model: Antigravity (Gemini 4 Neon)
- Date: 2026-12-02
- Prompt: "Create a Jupyter notebook `notebooks/01_explore_raw_data.ipynb` for Task 2.1 that calls each extractor, transforms each saved raw file, inspects every dataset with `df.head()`, `df.info()`, and `df.isna().sum()`, and summarizes the missing-value percentage per indicator."
- Result: Created and executed `notebooks/01_explore_raw_data.ipynb` with all outputs saved (commit `2dd0340` — `Lab 2: raw data exploration notebook (Task 2.1)`).
- Your changes: Added both raw-file missingness (%) and theoretical SSF panel gap (%) against `48 countries × 25 years (2000–2024) = 1,200` slots so that OWID/WHO (which omit null rows) can be compared fairly against World Bank (which emits explicit nulls).

## Prompt 4 – Alembic migration (`is_outlier`) and observation cleaning module (Task 2.2)
- Tool and model: Antigravity (Gemini 4 Neon)
- Date: 2026-12-02
- Prompt: "Add the `Sex` enum and boolean `is_outlier` column to `app/models.py`, create an Alembic migration to add `is_outlier` to PostgreSQL, and implement `etl/clean.py` with `_drop()` logging, malaria-specific `_INDICATOR_BOUNDS`, and per-indicator IQR outlier flagging (`Q1 - 1.5*IQR`, `Q3 + 1.5*IQR`)."
- Result: Updated `requirements.txt`, `app/models.py`, created `alembic.ini`, `alembic/env.py`, baseline (`7a722780dd77`) and `add_is_outlier_to_observation` (`67a712c33a8f`) migrations, and `etl/clean.py` (commit `0747f6b` — `Lab 2: Alembic migration and observation cleaning module with IQR outlier flag`).
- Your changes: Stamped the existing Lab 1 schema as the Alembic baseline before autogenerating `add_is_outlier_to_observation` so `alembic upgrade head` cleanly applies only the new column without recreating existing tables; configured `alembic/env.py` to load `DATABASE_URL` dynamically from `app.database` instead of hardcoding credentials in `alembic.ini`.

## Prompt 5 – Idempotent observation loader and per-source import scripts (Task 2.3)
- Tool and model: Antigravity (Gemini 4 Neon)
- Date: 2026-12-02
- Prompt: "Implement `etl/load.py` with PostgreSQL `INSERT ... ON CONFLICT DO UPDATE` upserts (for `country` and `observation`), `get_or_create_source`, `get_or_create_indicator` (storing `category` and `description`), and `log_import`, plus the three per-source import scripts (`etl/import_worldbank.py`, `etl/import_who.py`, `etl/import_owid.py`) and orchestrator (`etl/run_import.py`)."
- Result: Created `etl/load.py`, `etl/import_worldbank.py`, `etl/import_who.py`, `etl/import_owid.py`, and `etl/run_import.py` (commit `1b13f28` — `Lab 2: observation loader and per-source import scripts`).
- Your changes: Ensured `upsert_observations()` updates `value_low`, `value_high`, and `is_outlier` alongside `value` and `imported_at` on conflict with `uq_observation`, and logged the canonical source API URLs in `import_log` for full reproducibility.

## Prompt 6 – Data quality checks, results documentation, unit tests, and README (Task 2.4)
- Tool and model: Antigravity (Gemini 4 Neon)
- Date: 2026-12-02
- Prompt: "Create `db/quality_checks.sql` covering all Lab 2 overview and data quality queries adapted to our malaria indicators, run all queries against PostgreSQL, cross-check Nigeria (2018) across all three live sources, write `docs/lab2_results.md`, add ETL unit tests in `tests/test_etl.py`, and write a reproducible `README.md`."
- Result: Created `db/quality_checks.sql`, `docs/lab2_results.md`, `tests/test_etl.py`, and updated `README.md` and `docs/prompts/lab2.md` (commit: `Lab 2: data quality checks, results, tests and README`).
- Your changes: Switched the Task 2.4 cross-check year from 2021 to 2018 for Nigeria (`NGA`) so that all three sources (WHO GHO, World Bank, and Our World in Data — which reflects the 2018 Nigeria DHS ITN survey) have simultaneous observations for a direct 3-way comparison; investigated and documented the 1-row discrepancy between WHO `MALARIA_EST_INCIDENCE` (1,126 rows) and World Bank `SH.MLR.INCD.P3` (1,125 rows) as Mauritius (`MUS`) in 2021 (`0.0000`).

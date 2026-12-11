# Global Health Data Platform — Malaria in Sub-Saharan Africa

**Course:** Computer Science Perspectives in Global Health  
**Topic:** Malaria in Sub-Saharan Africa: Incidence Trends, Intervention Coverage, and Socio-Economic Determinants (`2000–2024`)

A layered Python + PostgreSQL data platform that extracts, cleans, validates, and stores country-level malaria epidemiology, intervention coverage, and socio-economic data for all **48 World Bank Sub-Saharan Africa (`SSF`)** economies from three public sources:
* **WHO Global Health Observatory (GHO OData API):** Modeled malaria incidence (`MALARIA_EST_INCIDENCE`), deaths (`MALARIA_EST_DEATHS`), and cases (`MALARIA_EST_CASES`) with 95% uncertainty intervals (`value_low`, `value_high`).
* **World Bank Indicators API v2:** Master `SSF` country list + ITN bed-net use (`SH.MLR.NETS.ZS`), antimalarial fever treatment (`SH.MLR.TRET.ZS`), current health expenditure (`SH.XPD.CHEX.GD.ZS`), GDP per capita (`NY.GDP.PCAP.CD`), infant mortality (`SP.DYN.IMRT.IN`), and malaria incidence fallback (`SH.MLR.INCD.P3`).
* **Our World in Data (Grapher CSV):** Under-5 ITN use (`children-sleeping-under-treated-bednet`) as an independent cross-check.

---

## Project Structure

```text
global_health_app/
├── alembic/                 # Database schema migrations (Lab 2: is_outlier)
├── app/
│   ├── main.py              # FastAPI application factory (create_app)
│   ├── dependencies.py      # FastAPI dependency injection wiring
│   ├── domain.py            # Frozen domain dataclasses shared across layers
│   ├── database.py          # SQLAlchemy engine & request-scoped session factory
│   ├── models.py            # ORM models (Source, Country, Indicator, Observation, ImportLog, Sex)
│   ├── create_tables.py     # Initial table creation helper (Lab 1)
│   ├── controllers/         # Presentation layer: SSR/CSR page routes, REST APIs & Plotly figures
│   ├── templates/           # Presentation layer: Jinja2 views (Pico CSS)
│   ├── static/js/           # Layered browser ES modules (api-client, models, views, pages)
│   ├── ml/                  # ML algorithm registry (Dummy, KNN, SVM), pipelines & binary metrics
│   ├── services/            # Service layer: observations, ETL, period averages, stats & ML
│   └── repositories/        # Data access layer: SQLAlchemy queries (observations, period averages, analysis)
├── data/raw/                # Gitignored raw API caches (who/, worldbank/, owid/)
├── db/
│   ├── schema.sql           # Star-like extended PostgreSQL schema design
│   └── quality_checks.sql   # Lab 2 overview & 7 data quality SQL verification queries
├── docs/
│   ├── img/                 # Lab 3, Lab 4, and Lab 5 UI screenshots
│   ├── lab2_results.md      # Lab 2 outputs: IQR outliers, idempotency, 7 SQL checks
│   ├── lab3_results.md      # Lab 3 screenshots, layer traces & architecture check
│   ├── lab4_results.md      # Lab 4 REST API contract, CSR layers & verification
│   ├── lab5_results.md      # Lab 5 analysis plan, real-data statistical & ML results
│   └── prompts/
│       ├── lab2.md          # Lab 2 AI prompt log
│       ├── lab3.md          # Lab 3 AI prompt log
│       ├── lab4.md          # Lab 4 AI prompt log
│       └── lab5.md          # Lab 5 AI prompt log
├── etl/
│   ├── extract_*.py         # WHO GHO, World Bank, and OWID raw extractors
│   ├── transform_*.py       # Raw-to-normalized DataFrame transforms + json_types.py
│   ├── clean.py             # Cleaning rules, indicator bounds & IQR outlier flag
│   ├── load.py              # Idempotent PostgreSQL upserts & import_log audit trail
│   ├── step_result.py       # Typed StepResult & StepStatus outcomes (Lab 3)
│   ├── import_runner.py     # Shared Transform & Load runner (Lab 3)
│   ├── import_*.py          # Per-source import_all() modules (CLI + web reusable)
│   └── run_import.py        # End-to-end CLI pipeline orchestrator (--download optional)
├── notebooks/
│   └── 01_explore_raw_data.ipynb # Task 2.1 raw download & missingness exploration
├── tests/
│   ├── conftest.py          # Temporary PostgreSQL test schema, seed data & safety nets
│   ├── test_architecture.py # AST dependency-rule check (Task 3.4)
│   ├── test_etl.py          # Lab 2 cleaning & transform unit tests
│   ├── test_etl_service.py  # EtlService unit tests with stub jobs
│   ├── test_etl_controller.py # /actions/* controller tests with FakeEtlService
│   ├── test_observation_service.py # ObservationService unit tests with FakeRepository
│   ├── test_observation_repository.py # Repository tests against PostgreSQL
│   └── test_observation_controller.py # GET / controller & filter tests via TestClient
├── .env.example             # Template for DATABASE_URL (copy to .env; never commit .env)
├── alembic.ini              # Alembic configuration
├── requirements.txt         # Python dependencies
└── schema_dump.sql          # Exported Lab 1 PostgreSQL schema
```

---

## Setup From Scratch

### 1. Prerequisites
* Python 3.12+ (tested on Python 3.14)
* PostgreSQL 16+ (tested on PostgreSQL 18.6 via Postgres.app on macOS; EDB ZIP on Windows)
* Git

### 2. Clone & Install Dependencies
```bash
git clone https://github.com/anaMariaBolohan/global-health-app.git
cd global-health-app
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### 3. Configure PostgreSQL & `.env`
Create the project role and database (connected as superuser `postgres`):
```sql
CREATE USER gh_user WITH PASSWORD 'gh_pass';
CREATE DATABASE global_health OWNER gh_user ENCODING 'UTF8';
```

Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```
Ensure `.env` contains:
```env
DATABASE_URL=postgresql+psycopg://gh_user:gh_pass@localhost:5432/global_health
```

### 4. Create Tables & Run Alembic Migrations
```bash
python -m app.create_tables
alembic stamp 7a722780dd77
alembic upgrade head
```
*(Or, on an existing Lab 1 database, simply run `alembic upgrade head` to apply the `is_outlier` column migration.)*

---

## Running the ETL Pipeline (Extraction + Import)

### Step A — Download Raw Data to `data/raw/`
Run the extractors once to cache raw responses locally (`data/raw/who/`, `data/raw/worldbank/`, `data/raw/owid/`):
```bash
python -m etl.run_import --download
```
Or run only the extraction step in Python:
```python
from etl.extract_owid import download_owid_chart
from etl.extract_who import download_who_indicator
from etl.extract_worldbank import download_worldbank_countries, download_worldbank_indicator

download_worldbank_countries()
for code in ("SH.MLR.NETS.ZS", "SH.MLR.TRET.ZS", "SH.XPD.CHEX.GD.ZS",
             "NY.GDP.PCAP.CD", "SP.DYN.IMRT.IN", "SH.MLR.INCD.P3"):
    download_worldbank_indicator(code, 2000, 2024)
for code in ("MALARIA_EST_INCIDENCE", "MALARIA_EST_DEATHS", "MALARIA_EST_CASES"):
    download_who_indicator(code, 2000)
download_owid_chart("children-sleeping-under-treated-bednet")
```

### Step B — Import Cached Raw Files Into PostgreSQL
Run World Bank first (populates the `country` table used to validate ISO3 codes for WHO and OWID):
```bash
python -m etl.import_worldbank
python -m etl.import_who
python -m etl.import_owid
```
All imports are **idempotent** (`INSERT ... ON CONFLICT ON CONSTRAINT uq_observation DO UPDATE`) and safe to re-run without creating duplicates.

---

## Running the Web Application (Labs 3, 4 & 5)

* **Run the web application (SSR + CSR + REST API + Statistical Analysis + ML Classification):**
  ```bash
  uvicorn app.main:app --reload
  ```
  * **Observations (SSR, Lab 3):** `http://127.0.0.1:8000/` — filterable table + browser ETL buttons.
  * **Averages per period (CSR, Lab 4):** `http://127.0.0.1:8000/period-averages` — interactive Chart.js line chart + table updated via `fetch()` without reloading the page.
  * **Statistical analysis (Lab 5):** `http://127.0.0.1:8000/analysis` — server-computed group comparisons (Mann-Whitney U / Kruskal-Wallis H), per-country OLS trends with 95% CIs, and Pearson/Spearman/controlled OLS scatter plots rendered with Plotly.
  * **Classification (Lab 5):** `http://127.0.0.1:8000/classification` — leak-free malaria incidence reduction classification (Dummy baseline, KNN, SVM; Hold-out, Leave-One-Out, and Nested CV) with dynamic hyperparameter forms and multi-run comparison.
  * **REST API Swagger UI (Labs 4 & 5):** `http://127.0.0.1:8000/api/docs` (OpenAPI JSON at `/api/openapi.json`).

---

## Verification & Tests

* **Run all 104 layered tests (architecture, ETL, service, repository, REST API, SSR/CSR pages, stats & ML):**
  ```bash
  python -m pytest -v
  ```
* **Run SQL data quality checks:**
  ```bash
  psql -U gh_user -h localhost -d global_health -f db/quality_checks.sql
  ```
* **Explore raw downloads & missingness:** Open [notebooks/01_explore_raw_data.ipynb](notebooks/01_explore_raw_data.ipynb) in Jupyter or VS Code.
* **Read lab results & prompt logs:** See [docs/lab2_results.md](docs/lab2_results.md), [docs/lab3_results.md](docs/lab3_results.md), [docs/lab4_results.md](docs/lab4_results.md), [docs/lab5_results.md](docs/lab5_results.md), and `docs/prompts/lab2.md`–`lab5.md`.

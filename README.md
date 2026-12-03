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
│   ├── database.py          # SQLAlchemy engine & session factory (reads .env)
│   ├── models.py            # ORM models (Source, Country, Indicator, Observation, ImportLog, Sex enum)
│   └── create_tables.py     # Initial table creation helper (Lab 1)
├── data/raw/                # Gitignored raw API caches (who/, worldbank/, owid/)
├── db/
│   ├── schema.sql           # Star-like extended PostgreSQL schema design
│   └── quality_checks.sql   # Lab 2 overview & 7 data quality SQL verification queries
├── docs/
│   ├── lab2_results.md      # Lab 2 outputs: IQR outliers, idempotency, 7 SQL checks, 3-source comparison
│   └── prompts/lab2.md      # Chronological AI prompt log linked to Git commits
├── etl/
│   ├── extract_who.py       # WHO GHO OData extractor (with $filter, paging, retries)
│   ├── extract_worldbank.py # World Bank v2 paginated extractor
│   ├── extract_owid.py      # OWID Grapher CSV extractor
│   ├── json_types.py        # JSON list & required-key validators
│   ├── transform_who.py     # WHO JSON -> normalized DataFrame (+ Low/High bounds)
│   ├── transform_worldbank.py # World Bank JSON -> SSF countries (+ UN subregions) & observations
│   ├── transform_owid.py    # OWID CSV -> normalized DataFrame
│   ├── clean.py             # Cleaning rules, indicator bounds & IQR outlier flag
│   ├── load.py              # Idempotent PostgreSQL upserts & import_log audit trail
│   ├── import_worldbank.py  # Load SSF countries + 6 World Bank indicators
│   ├── import_who.py        # Load 3 WHO GHO malaria indicators
│   ├── import_owid.py       # Load OWID ITN cross-check chart
│   └── run_import.py        # End-to-end pipeline orchestrator (--download optional)
├── notebooks/
│   └── 01_explore_raw_data.ipynb # Task 2.1 raw download & missingness exploration
├── tests/
│   └── test_etl.py          # Automated pytest suite for cleaning & transforms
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

## Verification & Tests

* **Run SQL data quality checks:**
  ```bash
  psql -U gh_user -h localhost -d global_health -f db/quality_checks.sql
  ```
* **Run automated ETL unit tests:**
  ```bash
  pytest -v
  ```
* **Explore raw downloads & missingness:** Open [notebooks/01_explore_raw_data.ipynb](notebooks/01_explore_raw_data.ipynb) in Jupyter or VS Code.
* **Read full Lab 2 results & explanations:** See [docs/lab2_results.md](docs/lab2_results.md) and [docs/prompts/lab2.md](docs/prompts/lab2.md).

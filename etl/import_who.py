"""Import WHO Global Health Observatory (GHO) malaria burden estimates."""

from __future__ import annotations

import logging
import sys
from pathlib import Path

from sqlalchemy.exc import SQLAlchemyError

from app.database import SessionLocal
from etl.clean import clean_observations
from etl.load import (
    get_or_create_indicator,
    get_or_create_source,
    get_valid_iso3,
    log_import,
    upsert_observations,
)
from etl.transform_who import transform_who_file

logger = logging.getLogger(__name__)

SOURCE_NAME = "WHO GHO"
SOURCE_URL = "https://ghoapi.azureedge.net/api/"
RAW_DIR = Path("data/raw/who")

# (code, name, unit, category, description, filename)
INDICATORS: tuple[tuple[str, str, str, str, str, str], ...] = (
    (
        "MALARIA_EST_INCIDENCE",
        "Malaria incidence (estimate)",
        "cases per 1,000 population at risk per year",
        "burden",
        "WHO modeled malaria incidence per 1,000 population at risk (SDG 3.3.3), with 95% uncertainty interval (value_low, value_high).",
        "MALARIA_EST_INCIDENCE_from2000.json",
    ),
    (
        "MALARIA_EST_DEATHS",
        "Malaria deaths (estimate)",
        "number of deaths per year",
        "burden",
        "WHO modeled annual number of malaria deaths, with 95% uncertainty interval (value_low, value_high).",
        "MALARIA_EST_DEATHS_from2000.json",
    ),
    (
        "MALARIA_EST_CASES",
        "Malaria cases (estimate)",
        "number of cases per year",
        "burden",
        "WHO modeled annual number of malaria cases, with 95% uncertainty interval (value_low, value_high).",
        "MALARIA_EST_CASES_from2000.json",
    ),
)


def run_import() -> int:
    """Load all cached WHO GHO malaria indicators into PostgreSQL."""
    failed: list[str] = []

    with SessionLocal() as session:
        valid_iso3 = get_valid_iso3(session)
        if not valid_iso3:
            print(
                "Country table is empty. Run `python -m etl.import_worldbank` first.",
                file=sys.stderr,
            )
            return 1

        source_id = get_or_create_source(session, SOURCE_NAME, SOURCE_URL)
        session.commit()

        for code, name, unit, category, description, filename in INDICATORS:
            path = RAW_DIR / filename
            if not path.exists():
                print(f"{code:<38} SKIP (missing {path.name})")
                continue
            try:
                raw = transform_who_file(path, code)
                cleaned = clean_observations(raw, valid_iso3)
                indicator_id = get_or_create_indicator(
                    session,
                    code,
                    name,
                    unit,
                    source_id,
                    category=category,
                    description=description,
                )
                loaded = upsert_observations(session, cleaned, indicator_id)
                api_url = (
                    f"{SOURCE_URL}{code}"
                    "?$filter=SpatialDimType eq 'COUNTRY' and TimeDim ge 2000"
                )
                log_import(session, SOURCE_NAME, code, api_url, loaded)
                session.commit()
                outliers = int(cleaned["is_outlier"].sum())
                print(
                    f"{code:<38} raw={len(raw):>6} "
                    f"clean={len(cleaned):>6} loaded={loaded:>6} outliers={outliers:>4}"
                )
            except (ValueError, OSError, SQLAlchemyError):
                session.rollback()
                logger.exception("%s: import failed", code)
                failed.append(code)

    if failed:
        print(f"FAILED indicators: {', '.join(failed)}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    sys.exit(run_import())

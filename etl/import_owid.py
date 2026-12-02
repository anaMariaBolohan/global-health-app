"""Import Our World in Data (OWID) malaria prevention indicators."""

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
from etl.transform_owid import transform_owid_file

logger = logging.getLogger(__name__)

SOURCE_NAME = "Our World in Data"
SOURCE_URL = "https://ourworldindata.org/grapher/"
RAW_DIR = Path("data/raw/owid")

# (code, name, unit, category, description, filename)
INDICATORS: tuple[tuple[str, str, str, str, str, str], ...] = (
    (
        "children-sleeping-under-treated-bednet",
        "Children sleeping under ITNs (OWID cross-check)",
        "% of under-5 population",
        "prevention",
        "Share of children under age 5 sleeping under insecticide-treated bed nets, curated by Our World in Data (cross-check of SH.MLR.NETS.ZS).",
        "children-sleeping-under-treated-bednet.csv",
    ),
)


def run_import() -> int:
    """Load all cached Our World in Data malaria charts into PostgreSQL."""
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
                raw = transform_owid_file(path, code)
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
                    f"{SOURCE_URL}{code}.csv"
                    "?v=1&csvType=full&useColumnShortNames=true"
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

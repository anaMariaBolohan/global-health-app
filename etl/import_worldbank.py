"""Import World Bank Sub-Saharan Africa countries and malaria-related indicators."""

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
    upsert_countries,
    upsert_observations,
)
from etl.transform_worldbank import (
    transform_worldbank_countries,
    transform_worldbank_file,
)

logger = logging.getLogger(__name__)

SOURCE_NAME = "World Bank"
SOURCE_URL = "https://api.worldbank.org/v2/"
RAW_DIR = Path("data/raw/worldbank")

# (code, name, unit, category, description, filename)
INDICATORS: tuple[tuple[str, str, str, str, str, str], ...] = (
    (
        "SH.MLR.NETS.ZS",
        "Use of insecticide-treated bed nets",
        "% of under-5 population",
        "prevention",
        "Percentage of children under age 5 sleeping under an insecticide-treated bed net (DHS/MICS/MIS surveys).",
        "SH.MLR.NETS.ZS_2000_2024.json",
    ),
    (
        "SH.MLR.TRET.ZS",
        "Children with fever receiving antimalarial drugs",
        "% of children under 5 with fever",
        "treatment",
        "Percentage of children under age 5 with fever in the last 2 weeks who received any antimalarial drugs.",
        "SH.MLR.TRET.ZS_2000_2024.json",
    ),
    (
        "SH.XPD.CHEX.GD.ZS",
        "Current health expenditure",
        "% of GDP",
        "financing",
        "Level of current health expenditure expressed as a percentage of GDP (WHO Global Health Expenditure Database via World Bank).",
        "SH.XPD.CHEX.GD.ZS_2000_2024.json",
    ),
    (
        "NY.GDP.PCAP.CD",
        "GDP per capita",
        "current US$",
        "socioeconomic",
        "Gross domestic product divided by midyear population, in current US dollars.",
        "NY.GDP.PCAP.CD_2000_2024.json",
    ),
    (
        "SP.DYN.IMRT.IN",
        "Infant mortality rate",
        "per 1,000 live births",
        "socioeconomic",
        "Number of infants dying before reaching one year of age, per 1,000 live births in a given year.",
        "SP.DYN.IMRT.IN_2000_2024.json",
    ),
    (
        "SH.MLR.INCD.P3",
        "Malaria incidence (World Bank copy of WHO estimate)",
        "cases per 1,000 population at risk per year",
        "burden",
        "Incidence of malaria per 1,000 population at risk (WHO estimate redistributed via World Bank; no uncertainty bounds).",
        "SH.MLR.INCD.P3_2000_2024.json",
    ),
)


def run_import() -> int:
    """Load the World Bank SSF country table and all cached World Bank indicators."""
    countries_path = RAW_DIR / "countries.json"
    if not countries_path.exists():
        print(f"ERROR: missing {countries_path}. Run World Bank extraction first.", file=sys.stderr)
        return 1

    failed: list[str] = []

    with SessionLocal() as session:
        source_id = get_or_create_source(session, SOURCE_NAME, SOURCE_URL)

        countries_df = transform_worldbank_countries(countries_path, region_id="SSF")
        n_countries = upsert_countries(session, countries_df)
        session.commit()
        print(f"{'country (SSF)':<38} loaded={n_countries:>6}")

        valid_iso3 = get_valid_iso3(session)

        for code, name, unit, category, description, filename in INDICATORS:
            path = RAW_DIR / filename
            if not path.exists():
                print(f"{code:<38} SKIP (missing {path.name})")
                continue
            try:
                raw = transform_worldbank_file(path, code)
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
                    f"{SOURCE_URL}country/all/indicator/{code}"
                    "?format=json&date=2000:2024&per_page=1000"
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

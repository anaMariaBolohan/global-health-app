"""Import World Bank Sub-Saharan Africa countries and malaria-related indicators."""

from __future__ import annotations

import logging

from app.database import SessionLocal
from etl.import_runner import (
    IMPORT_ERRORS,
    RAW_ROOT,
    IndicatorSpec,
    SourceSpec,
    import_indicators_with_session,
    report_and_exit_on_failure,
)
from etl.load import get_or_create_source, get_valid_iso3, upsert_countries
from etl.step_result import StepResult
from etl.transform_worldbank import (
    transform_worldbank_countries,
    transform_worldbank_file,
)

logger = logging.getLogger(__name__)

SOURCE = SourceSpec(
    name="World Bank",
    url="https://api.worldbank.org/v2/",
    raw_dir=RAW_ROOT / "worldbank",
)

COUNTRIES_FILENAME = "countries.json"

INDICATORS: tuple[IndicatorSpec, ...] = (
    IndicatorSpec(
        code="SH.MLR.NETS.ZS",
        remote_id="SH.MLR.NETS.ZS",
        name="Use of insecticide-treated bed nets",
        unit="% of under-5 population",
        category="prevention",
        description="Percentage of children under age 5 sleeping under an insecticide-treated bed net (DHS/MICS/MIS surveys).",
        raw_filename="SH.MLR.NETS.ZS_2000_2024.json",
        log_url="https://api.worldbank.org/v2/country/all/indicator/SH.MLR.NETS.ZS?format=json&date=2000:2024&per_page=1000",
    ),
    IndicatorSpec(
        code="SH.MLR.TRET.ZS",
        remote_id="SH.MLR.TRET.ZS",
        name="Children with fever receiving antimalarial drugs",
        unit="% of children under 5 with fever",
        category="treatment",
        description="Percentage of children under age 5 with fever in the last 2 weeks who received any antimalarial drugs.",
        raw_filename="SH.MLR.TRET.ZS_2000_2024.json",
        log_url="https://api.worldbank.org/v2/country/all/indicator/SH.MLR.TRET.ZS?format=json&date=2000:2024&per_page=1000",
    ),
    IndicatorSpec(
        code="SH.XPD.CHEX.GD.ZS",
        remote_id="SH.XPD.CHEX.GD.ZS",
        name="Current health expenditure",
        unit="% of GDP",
        category="financing",
        description="Level of current health expenditure expressed as a percentage of GDP (WHO Global Health Expenditure Database via World Bank).",
        raw_filename="SH.XPD.CHEX.GD.ZS_2000_2024.json",
        log_url="https://api.worldbank.org/v2/country/all/indicator/SH.XPD.CHEX.GD.ZS?format=json&date=2000:2024&per_page=1000",
    ),
    IndicatorSpec(
        code="NY.GDP.PCAP.CD",
        remote_id="NY.GDP.PCAP.CD",
        name="GDP per capita",
        unit="current US$",
        category="socioeconomic",
        description="Gross domestic product divided by midyear population, in current US dollars.",
        raw_filename="NY.GDP.PCAP.CD_2000_2024.json",
        log_url="https://api.worldbank.org/v2/country/all/indicator/NY.GDP.PCAP.CD?format=json&date=2000:2024&per_page=1000",
    ),
    IndicatorSpec(
        code="SP.DYN.IMRT.IN",
        remote_id="SP.DYN.IMRT.IN",
        name="Infant mortality rate",
        unit="per 1,000 live births",
        category="socioeconomic",
        description="Number of infants dying before reaching one year of age, per 1,000 live births in a given year.",
        raw_filename="SP.DYN.IMRT.IN_2000_2024.json",
        log_url="https://api.worldbank.org/v2/country/all/indicator/SP.DYN.IMRT.IN?format=json&date=2000:2024&per_page=1000",
    ),
    IndicatorSpec(
        code="SH.MLR.INCD.P3",
        remote_id="SH.MLR.INCD.P3",
        name="Malaria incidence (World Bank copy of WHO estimate)",
        unit="cases per 1,000 population at risk per year",
        category="burden",
        description="Incidence of malaria per 1,000 population at risk (WHO estimate redistributed via World Bank; no uncertainty bounds).",
        raw_filename="SH.MLR.INCD.P3_2000_2024.json",
        log_url="https://api.worldbank.org/v2/country/all/indicator/SH.MLR.INCD.P3?format=json&date=2000:2024&per_page=1000",
    ),
)


def import_all() -> list[StepResult]:
    """Load the World Bank SSF country table and all cached World Bank indicators."""
    countries_path = SOURCE.raw_dir / COUNTRIES_FILENAME
    if not countries_path.exists():
        return [
            StepResult.skipped(
                SOURCE.name,
                "countries",
                f"missing {countries_path.name}; run Extract first",
            )
        ]

    results: list[StepResult] = []
    with SessionLocal() as session:
        try:
            source_id = get_or_create_source(session, SOURCE.name, SOURCE.url)
            countries_df = transform_worldbank_countries(countries_path, region_id="SSF")
            n_countries = upsert_countries(session, countries_df)
            session.commit()
            results.append(
                StepResult.ok(SOURCE.name, "countries (SSF)", f"loaded={n_countries}")
            )
        except IMPORT_ERRORS as error:
            session.rollback()
            logger.exception("World Bank countries import failed")
            return [StepResult.from_error(SOURCE.name, "countries (SSF)", error)]

        valid_iso3 = get_valid_iso3(session)
        results.extend(
            import_indicators_with_session(
                session,
                SOURCE,
                INDICATORS,
                transform_worldbank_file,
                valid_iso3,
                source_id,
            )
        )
    return results


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    report_and_exit_on_failure(import_all())

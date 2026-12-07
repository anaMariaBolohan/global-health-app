"""Import WHO Global Health Observatory (GHO) malaria burden estimates."""

from __future__ import annotations

import logging

from etl.import_runner import (
    RAW_ROOT,
    IndicatorSpec,
    SourceSpec,
    import_for_loaded_countries,
    report_and_exit_on_failure,
)
from etl.step_result import StepResult
from etl.transform_who import transform_who_file

SOURCE = SourceSpec(
    name="WHO GHO",
    url="https://ghoapi.azureedge.net/api/",
    raw_dir=RAW_ROOT / "who",
)

INDICATORS: tuple[IndicatorSpec, ...] = (
    IndicatorSpec(
        code="MALARIA_EST_INCIDENCE",
        remote_id="MALARIA_EST_INCIDENCE",
        name="Malaria incidence (estimate)",
        unit="cases per 1,000 population at risk per year",
        category="burden",
        description="WHO modeled malaria incidence per 1,000 population at risk (SDG 3.3.3), with 95% uncertainty interval (value_low, value_high).",
        raw_filename="MALARIA_EST_INCIDENCE_from2000.json",
        log_url="https://ghoapi.azureedge.net/api/MALARIA_EST_INCIDENCE?$filter=SpatialDimType eq 'COUNTRY' and TimeDim ge 2000",
    ),
    IndicatorSpec(
        code="MALARIA_EST_DEATHS",
        remote_id="MALARIA_EST_DEATHS",
        name="Malaria deaths (estimate)",
        unit="number of deaths per year",
        category="burden",
        description="WHO modeled annual number of malaria deaths, with 95% uncertainty interval (value_low, value_high).",
        raw_filename="MALARIA_EST_DEATHS_from2000.json",
        log_url="https://ghoapi.azureedge.net/api/MALARIA_EST_DEATHS?$filter=SpatialDimType eq 'COUNTRY' and TimeDim ge 2000",
    ),
    IndicatorSpec(
        code="MALARIA_EST_CASES",
        remote_id="MALARIA_EST_CASES",
        name="Malaria cases (estimate)",
        unit="number of cases per year",
        category="burden",
        description="WHO modeled annual number of malaria cases, with 95% uncertainty interval (value_low, value_high).",
        raw_filename="MALARIA_EST_CASES_from2000.json",
        log_url="https://ghoapi.azureedge.net/api/MALARIA_EST_CASES?$filter=SpatialDimType eq 'COUNTRY' and TimeDim ge 2000",
    ),
)


def import_all() -> list[StepResult]:
    """Load all cached WHO GHO malaria indicators into PostgreSQL."""
    return import_for_loaded_countries(SOURCE, INDICATORS, transform_who_file)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    report_and_exit_on_failure(import_all())

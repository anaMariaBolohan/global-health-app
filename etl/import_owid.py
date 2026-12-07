"""Import Our World in Data (OWID) malaria prevention indicators."""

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
from etl.transform_owid import transform_owid_file

SOURCE = SourceSpec(
    name="Our World in Data",
    url="https://ourworldindata.org/grapher/",
    raw_dir=RAW_ROOT / "owid",
)

INDICATORS: tuple[IndicatorSpec, ...] = (
    IndicatorSpec(
        code="children-sleeping-under-treated-bednet",
        remote_id="children-sleeping-under-treated-bednet",
        name="Children sleeping under ITNs (OWID cross-check)",
        unit="% of under-5 population",
        category="prevention",
        description="Share of children under age 5 sleeping under insecticide-treated bed nets, curated by Our World in Data (cross-check of SH.MLR.NETS.ZS).",
        raw_filename="children-sleeping-under-treated-bednet.csv",
        log_url="https://ourworldindata.org/grapher/children-sleeping-under-treated-bednet.csv?v=1&csvType=full&useColumnShortNames=true",
    ),
)


def import_all() -> list[StepResult]:
    """Load all cached Our World in Data malaria charts into PostgreSQL."""
    return import_for_loaded_countries(SOURCE, INDICATORS, transform_owid_file)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    report_and_exit_on_failure(import_all())

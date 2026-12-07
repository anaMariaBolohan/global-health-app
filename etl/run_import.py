"""Convenience CLI runner for the full ETL pipeline.

Usage:
    python -m etl.run_import             # import from cached files in data/raw/
    python -m etl.run_import --download  # re-download raw files first, then import
"""

from __future__ import annotations

import argparse
import logging

from etl import import_owid, import_who, import_worldbank
from etl.extract_owid import download_owid_chart
from etl.extract_who import download_who_indicator
from etl.extract_worldbank import (
    download_worldbank_countries,
    download_worldbank_indicator,
)
from etl.import_runner import report_and_exit_on_failure
from etl.step_result import StepResult


def download_all() -> None:
    """Download all raw files for the Malaria in Sub-Saharan Africa project."""
    download_worldbank_countries()
    for ind in import_worldbank.INDICATORS:
        download_worldbank_indicator(ind.remote_id, 2000, 2024)
    for ind in import_who.INDICATORS:
        download_who_indicator(ind.remote_id, 2000)
    for ind in import_owid.INDICATORS:
        download_owid_chart(ind.remote_id)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run the Malaria SSA ETL pipeline.")
    parser.add_argument(
        "--download",
        action="store_true",
        help="Re-download raw data from external APIs before importing.",
    )
    args = parser.parse_args()

    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

    if args.download:
        download_all()

    results: list[StepResult] = []
    for mod in (import_worldbank, import_who, import_owid):
        results.extend(mod.import_all())

    report_and_exit_on_failure(results)


if __name__ == "__main__":
    main()

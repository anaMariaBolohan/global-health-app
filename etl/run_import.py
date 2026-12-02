"""Convenience runner for the full Lab 2 ETL pipeline.

Usage:
    python -m etl.run_import             # import from cached files in data/raw/
    python -m etl.run_import --download  # re-download raw files first, then import
"""

from __future__ import annotations

import argparse
import logging
import sys

from etl import import_owid, import_who, import_worldbank
from etl.extract_owid import download_owid_chart
from etl.extract_who import download_who_indicator
from etl.extract_worldbank import (
    download_worldbank_countries,
    download_worldbank_indicator,
)


def download_all() -> None:
    """Download all raw files for the Malaria in Sub-Saharan Africa project."""
    download_worldbank_countries()
    for code, *_ in import_worldbank.INDICATORS:
        download_worldbank_indicator(code, 2000, 2024)
    for code, *_ in import_who.INDICATORS:
        download_who_indicator(code, 2000)
    for code, *_ in import_owid.INDICATORS:
        download_owid_chart(code)


def main() -> int:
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

    for label, mod in (
        ("World Bank", import_worldbank),
        ("WHO GHO", import_who),
        ("Our World in Data", import_owid),
    ):
        print(f"\n--- Importing {label} ---")
        rc = mod.run_import()
        if rc != 0:
            return rc

    return 0


if __name__ == "__main__":
    sys.exit(main())

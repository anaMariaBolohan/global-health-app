"""Transform cached Our World in Data (OWID) CSV files into the normalized schema."""

from __future__ import annotations

from pathlib import Path

import pandas as pd


def transform_owid_file(path: Path, code: str) -> pd.DataFrame:
    """Turn a cached OWID Grapher CSV file into a normalized observations DataFrame.

    Validates that the CSV contains ``entity``, ``code``, ``year`` (case-insensitive)
    and exactly one indicator value column.
    """
    # keep_default_na=True for numeric values, while preserving Namibia's code if needed
    raw = pd.read_csv(path, dtype={"code": "string", "Code": "string"})
    col_map = {c.lower(): c for c in raw.columns}

    required = {"entity", "code", "year"}
    missing = required - set(col_map)
    if missing:
        raise ValueError(
            f"{path}: OWID CSV missing required columns {sorted(missing)}; "
            f"found {list(raw.columns)}"
        )

    value_cols = [c for c in raw.columns if c.lower() not in required]
    if len(value_cols) != 1:
        raise ValueError(
            f"{path}: expected exactly 1 value column in OWID CSV, found {value_cols}"
        )

    value_col = value_cols[0]
    return pd.DataFrame(
        {
            "country_iso3": raw[col_map["code"]],
            "indicator_code": code,
            "year": raw[col_map["year"]],
            "sex": None,
            "value": raw[value_col],
            "value_low": None,
            "value_high": None,
        }
    )

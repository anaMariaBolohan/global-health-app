"""Transform cached WHO GHO OData JSON files into the normalized observation schema."""

from __future__ import annotations

from pathlib import Path

import pandas as pd

from etl.json_types import read_json_records, require_keys

_SEX_DIMENSION = "SEX"
_REQUIRED_KEYS = ("SpatialDim", "TimeDim", "NumericValue")


def transform_who_file(path: Path, code: str) -> pd.DataFrame:
    """Turn a cached WHO GHO JSON file into a normalized observations DataFrame.

    Columns returned:
        country_iso3, indicator_code, year, sex, value, value_low, value_high

    ``Dim1`` is treated as sex only when ``Dim1Type`` is ``"SEX"``; rows
    disaggregated by any other dimension (e.g., age group or residence area)
    are excluded.
    """
    records = read_json_records(path)
    if not records:
        return pd.DataFrame(
            columns=[
                "country_iso3",
                "indicator_code",
                "year",
                "sex",
                "value",
                "value_low",
                "value_high",
            ]
        )

    require_keys(records, _REQUIRED_KEYS, source_label=str(path))
    raw = pd.DataFrame(records)

    if "Dim1" in raw and "Dim1Type" in raw:
        dim1_type = raw["Dim1Type"]
        raw = raw[dim1_type.isna() | (dim1_type == _SEX_DIMENSION)].copy()
        sex = raw["Dim1"].where(raw["Dim1Type"] == _SEX_DIMENSION)
    else:
        sex = None

    value_low = raw["Low"] if "Low" in raw else None
    value_high = raw["High"] if "High" in raw else None

    return pd.DataFrame(
        {
            "country_iso3": raw["SpatialDim"],
            "indicator_code": code,
            "year": raw["TimeDim"],
            "sex": sex,
            "value": raw["NumericValue"],
            "value_low": value_low,
            "value_high": value_high,
        }
    )

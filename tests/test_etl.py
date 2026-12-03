"""Unit tests for the Lab 2 ETL cleaning, IQR outlier flagging, and transform helpers."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import pytest

from etl.clean import clean_observations
from etl.json_types import read_json_records, require_keys
from etl.transform_who import transform_who_file
from etl.transform_worldbank import transform_worldbank_countries


def test_clean_observations_drops_invalid_rows_and_harmonizes_sex() -> None:
    raw = pd.DataFrame(
        [
            # Valid row with messy casing and WHO sex code
            {"country_iso3": " nga ", "indicator_code": "SH.MLR.NETS.ZS", "year": "2018", "sex": "SEX_BTSX", "value": "52.2"},
            # Non-SSF / aggregate code -> dropped
            {"country_iso3": "WLD", "indicator_code": "SH.MLR.NETS.ZS", "year": 2018, "sex": None, "value": 40.0},
            # Missing value -> dropped (never converted to 0)
            {"country_iso3": "KEN", "indicator_code": "SH.MLR.NETS.ZS", "year": 2018, "sex": None, "value": None},
            # Fractional year -> dropped
            {"country_iso3": "KEN", "indicator_code": "SH.MLR.NETS.ZS", "year": 2018.5, "sex": None, "value": 30.0},
            # Out of study window -> dropped
            {"country_iso3": "KEN", "indicator_code": "SH.MLR.NETS.ZS", "year": 1995, "sex": None, "value": 10.0},
            # Unknown sex code -> dropped
            {"country_iso3": "KEN", "indicator_code": "SH.MLR.NETS.ZS", "year": 2019, "sex": "UNKNOWN", "value": 30.0},
            # Out of bounds percentage (>100) -> dropped
            {"country_iso3": "KEN", "indicator_code": "SH.MLR.NETS.ZS", "year": 2020, "sex": None, "value": 105.0},
            # Duplicate key -> keep last (60.0)
            {"country_iso3": "NGA", "indicator_code": "SH.MLR.NETS.ZS", "year": 2018, "sex": "BTSX", "value": 60.0},
        ]
    )

    cleaned = clean_observations(raw, valid_iso3={"NGA", "KEN"})
    assert len(cleaned) == 1
    row = cleaned.iloc[0]
    assert row["country_iso3"] == "NGA"
    assert row["year"] == 2018
    assert row["sex"] == "BTSX"
    assert row["value"] == pytest.approx(60.0)
    assert bool(row["is_outlier"]) is False


def test_iqr_outlier_flag_marks_without_dropping() -> None:
    raw = pd.DataFrame(
        [
            {"country_iso3": "NGA", "indicator_code": "NY.GDP.PCAP.CD", "year": 2010, "sex": None, "value": 1000},
            {"country_iso3": "NGA", "indicator_code": "NY.GDP.PCAP.CD", "year": 2011, "sex": None, "value": 1100},
            {"country_iso3": "NGA", "indicator_code": "NY.GDP.PCAP.CD", "year": 2012, "sex": None, "value": 1200},
            {"country_iso3": "NGA", "indicator_code": "NY.GDP.PCAP.CD", "year": 2013, "sex": None, "value": 1300},
            {"country_iso3": "NGA", "indicator_code": "NY.GDP.PCAP.CD", "year": 2014, "sex": None, "value": 1400},
            {"country_iso3": "SYC", "indicator_code": "NY.GDP.PCAP.CD", "year": 2014, "sex": None, "value": 18000},
        ]
    )

    cleaned = clean_observations(raw, valid_iso3={"NGA", "SYC"})
    assert len(cleaned) == 6
    syc_row = cleaned[cleaned["country_iso3"] == "SYC"].iloc[0]
    assert bool(syc_row["is_outlier"]) is True
    assert int(cleaned["is_outlier"].sum()) == 1


def test_transform_who_filters_non_sex_dimensions_and_keeps_bounds(tmp_path: Path) -> None:
    sample = [
        {
            "SpatialDim": "NGA",
            "TimeDim": 2018,
            "Dim1": None,
            "Dim1Type": None,
            "NumericValue": 291.0735,
            "Low": 228.9834,
            "High": 367.0693,
        },
        {
            "SpatialDim": "NGA",
            "TimeDim": 2018,
            "Dim1": "RESIDENCEAREATYPE_RUR",
            "Dim1Type": "RESIDENCEAREATYPE",
            "NumericValue": 310.0,
            "Low": None,
            "High": None,
        },
    ]
    raw_file = tmp_path / "who.json"
    raw_file.write_text(json.dumps(sample), encoding="utf-8")

    df = transform_who_file(raw_file, "MALARIA_EST_INCIDENCE")
    assert len(df) == 1
    assert df.iloc[0]["value_low"] == pytest.approx(228.9834)
    assert df.iloc[0]["value_high"] == pytest.approx(367.0693)


def test_transform_worldbank_countries_drops_aggregates_and_preserves_namibia_iso2(tmp_path: Path) -> None:
    sample = [
        {
            "id": "WLD",
            "iso2Code": "1W",
            "name": "World",
            "region": {"id": "NA", "value": "Aggregates"},
            "incomeLevel": {"id": "NA", "value": "Aggregates"},
        },
        {
            "id": "NAM",
            "iso2Code": "NA",
            "name": "Namibia",
            "region": {"id": "SSF", "value": "Sub-Saharan Africa "},
            "incomeLevel": {"id": "UMC", "value": "Upper middle income"},
        },
    ]
    raw_file = tmp_path / "countries.json"
    raw_file.write_text(json.dumps(sample), encoding="utf-8")

    df = transform_worldbank_countries(raw_file, region_id="SSF")
    assert len(df) == 1
    assert df.iloc[0]["iso3"] == "NAM"
    assert df.iloc[0]["iso2"] == "NA"
    assert df.iloc[0]["subregion"] == "Southern Africa"


def test_json_types_validation_raises_clear_errors(tmp_path: Path) -> None:
    bad = tmp_path / "bad.json"
    bad.write_text('{"not": "a list"}', encoding="utf-8")
    with pytest.raises(ValueError, match="expected a JSON list"):
        read_json_records(bad)

    with pytest.raises(ValueError, match="missing required keys"):
        require_keys([{"a": 1}], ("a", "b"))

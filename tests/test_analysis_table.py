"""Unit tests for long-to-wide country pivoting and log10 transformation."""

from __future__ import annotations

import math

import pandas as pd
import pytest

from app.domain import CountryValue
from app.services.analysis_table import NO_GROUP, analysis_table, apply_log10


def test_analysis_table_pivots_and_preserves_countries_without_group() -> None:
    rows = [
        CountryValue("NGA", "Nigeria", "West Africa", "MALARIA_EST_INCIDENCE", 290.0),
        CountryValue("NGA", "Nigeria", "West Africa", "NY.GDP.PCAP.CD", 2000.0),
        CountryValue("FRA", "France", None, "NY.GDP.PCAP.CD", 40000.0),
    ]

    wide = analysis_table(rows)
    assert len(wide) == 2
    assert ("FRA", "France", NO_GROUP) in wide.index
    assert pd.isna(wide.loc[("FRA", "France", NO_GROUP), "MALARIA_EST_INCIDENCE"])
    assert wide.loc[("NGA", "Nigeria", "West Africa"), "MALARIA_EST_INCIDENCE"] == pytest.approx(290.0)


def test_apply_log10_handles_positive_and_non_positive_values() -> None:
    s = pd.Series([100.0, 1000.0, 0.0, -5.0])
    out = apply_log10(s)
    assert out.iloc[0] == pytest.approx(2.0)
    assert out.iloc[1] == pytest.approx(3.0)
    assert math.isnan(out.iloc[2])
    assert math.isnan(out.iloc[3])

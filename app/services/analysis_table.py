"""Pivot long country-indicator rows into one wide row per country for stats & ML."""

from __future__ import annotations

from collections.abc import Sequence

import numpy as np
import pandas as pd

from app.domain import CountryValue

LOG10_INDICATORS: frozenset[str] = frozenset({"NY.GDP.PCAP.CD"})
NO_GROUP = "(unclassified)"


def analysis_table(rows: Sequence[CountryValue]) -> pd.DataFrame:
    """Pivot long CountryValue rows into a wide DataFrame (one row per country).

    Countries without a group label get ``NO_GROUP`` so pandas ``pivot()`` never
    silently drops rows whose index contains ``None``.
    """
    if not rows:
        return pd.DataFrame()

    long_df = pd.DataFrame(
        [
            {
                "country_iso3": r.country_iso3,
                "country_name": r.country_name,
                "group": r.group if r.group is not None else NO_GROUP,
                "indicator_code": r.indicator_code,
                "value": float(r.value),
            }
            for r in rows
        ]
    )

    return long_df.pivot(
        index=["country_iso3", "country_name", "group"],
        columns="indicator_code",
        values="value",
    )


def apply_log10(series: pd.Series) -> pd.Series:
    """Compute base-10 logarithm, turning non-positive entries into NaN cleanly."""
    positive = series.where(series > 0)
    return pd.Series(np.log10(positive), index=series.index)

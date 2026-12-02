"""Observation cleaning pipeline and IQR outlier flagging (Lab 2, Tasks 2.2 & 2.3)."""

from __future__ import annotations

import logging
from collections.abc import Collection
from dataclasses import dataclass

import pandas as pd

from app.models import Sex

logger = logging.getLogger(__name__)

_KEY_COLUMNS = ["country_iso3", "indicator_code", "year", "sex"]

_VALID_SEX: frozenset[str] = frozenset(member.value for member in Sex)

_SEX_MAP: dict[str, str] = {
    "SEX_BTSX": Sex.BOTH.value,
    "SEX_MLE": Sex.MALE.value,
    "SEX_FMLE": Sex.FEMALE.value,
    "BTSX": Sex.BOTH.value,
    "MLE": Sex.MALE.value,
    "FMLE": Sex.FEMALE.value,
    "BOTH": Sex.BOTH.value,
    "TOTAL": Sex.BOTH.value,
    "ALL": Sex.BOTH.value,
    "MALE": Sex.MALE.value,
    "M": Sex.MALE.value,
    "FEMALE": Sex.FEMALE.value,
    "F": Sex.FEMALE.value,
}


@dataclass(frozen=True)
class _Bounds:
    low: float
    high: float
    low_inclusive: bool = True
    high_inclusive: bool = True


_INDICATOR_BOUNDS: dict[str, _Bounds] = {
    # WHO GHO malaria burden estimates
    "MALARIA_EST_INCIDENCE": _Bounds(0, 1_000),
    "MALARIA_EST_CASES": _Bounds(0, 150_000_000),
    "MALARIA_EST_DEATHS": _Bounds(0, 1_000_000),
    # World Bank malaria intervention & fallback indicators
    "SH.MLR.NETS.ZS": _Bounds(0, 100),
    "SH.MLR.TRET.ZS": _Bounds(0, 100),
    "SH.MLR.INCD.P3": _Bounds(0, 1_000),
    # World Bank health financing & socioeconomic controls
    "SH.XPD.CHEX.GD.ZS": _Bounds(0, 100, low_inclusive=False),
    "NY.GDP.PCAP.CD": _Bounds(0, 500_000, low_inclusive=False),
    "SP.DYN.IMRT.IN": _Bounds(0, 500, low_inclusive=False),
    # Our World in Data cross-check
    "children-sleeping-under-treated-bednet": _Bounds(0, 100),
}


def _drop(
    cleaned: pd.DataFrame,
    mask: pd.Series,
    reason: str,
) -> pd.DataFrame:
    """Drop the rows where ``mask`` is true, logging how many and why."""
    dropped = int(mask.sum())
    if dropped:
        logger.info("dropped %d observation rows: %s", dropped, reason)
    return cleaned[~mask]


def _out_of_bounds(df: pd.DataFrame) -> pd.Series:
    """Return a boolean mask for rows whose value lies outside plausible bounds."""
    mask = pd.Series(False, index=df.index)
    for code, bounds in _INDICATOR_BOUNDS.items():
        in_ind = df["indicator_code"] == code
        if not in_ind.any():
            continue
        vals = df.loc[in_ind, "value"]
        below = vals < bounds.low if bounds.low_inclusive else vals <= bounds.low
        above = vals > bounds.high if bounds.high_inclusive else vals >= bounds.high
        mask.loc[in_ind] = below | above
    return mask


def _flag_iqr_outliers(df: pd.DataFrame) -> pd.Series:
    """Flag rows outside [Q1 - 1.5*IQR, Q3 + 1.5*IQR] per indicator (Task 2.2).

    Rows are flagged rather than dropped so analysts can inspect high-burden
    or high-income Sub-Saharan African economies transparently.
    """
    flags = pd.Series(False, index=df.index, dtype=bool)
    for code, group in df.groupby("indicator_code", sort=False):
        if len(group) < 4:
            continue
        q1 = float(group["value"].quantile(0.25))
        q3 = float(group["value"].quantile(0.75))
        iqr = q3 - q1
        lower = q1 - 1.5 * iqr
        upper = q3 + 1.5 * iqr
        outlier_mask = (group["value"] < lower) | (group["value"] > upper)
        flags.loc[group.index] = outlier_mask
        n_flagged = int(outlier_mask.sum())
        logger.info(
            "IQR outlier check for %s: Q1=%.4f Q3=%.4f IQR=%.4f bounds=[%.4f, %.4f] flagged=%d/%d",
            code,
            q1,
            q3,
            iqr,
            lower,
            upper,
            n_flagged,
            len(group),
        )
    return flags


def clean_observations(
    raw: pd.DataFrame,
    valid_iso3: Collection[str],
    *,
    year_window: tuple[int, int] = (2000, 2024),
) -> pd.DataFrame:
    """Apply all Lab 2 cleaning rules and add the boolean ``is_outlier`` column."""
    cleaned = raw.copy()

    for optional_col in ("value_low", "value_high"):
        if optional_col not in cleaned.columns:
            cleaned[optional_col] = None

    if cleaned.empty:
        cleaned["is_outlier"] = pd.Series(dtype=bool)
        return cleaned

    valid_set = {str(code).strip().upper() for code in valid_iso3}

    # 1. Standardize identifiers
    cleaned["country_iso3"] = (
        cleaned["country_iso3"].astype("string").str.strip().str.upper()
    )
    cleaned["indicator_code"] = (
        cleaned["indicator_code"].astype("string").str.strip()
    )

    # 2. Filter to valid countries (removes aggregates and out-of-scope countries)
    cleaned = _drop(
        cleaned,
        cleaned["country_iso3"].isna() | ~cleaned["country_iso3"].isin(valid_set),
        "country_iso3 not in valid country table",
    )

    # 3. Numeric conversion (years, central values, and optional uncertainty bounds)
    cleaned["year"] = pd.to_numeric(cleaned["year"], errors="coerce")
    cleaned["value"] = pd.to_numeric(cleaned["value"], errors="coerce")
    cleaned["value_low"] = pd.to_numeric(cleaned["value_low"], errors="coerce")
    cleaned["value_high"] = pd.to_numeric(cleaned["value_high"], errors="coerce")

    # 4. Handling missing values: drop missing/non-numeric year or value; never impute as 0
    cleaned = _drop(
        cleaned,
        cleaned["year"].isna() | cleaned["value"].isna(),
        "missing or non-numeric year/value",
    )

    # 5. Whole years: astype(int) would truncate 2010.5 to 2010 and overwrite real rows
    cleaned = _drop(
        cleaned,
        cleaned["year"] % 1 != 0,
        "year is not a whole number",
    )
    cleaned["year"] = cleaned["year"].astype(int)

    # 6. Year window filter
    min_year, max_year = year_window
    cleaned = _drop(
        cleaned,
        ~cleaned["year"].between(min_year, max_year),
        f"year outside study window [{min_year}, {max_year}]",
    )

    # 7. Harmonize sex categories using Sex enum from app.models
    sex_series = cleaned["sex"].astype("string").str.strip().str.upper()
    cleaned["sex"] = sex_series.fillna(Sex.BOTH.value).replace(_SEX_MAP)
    cleaned = _drop(
        cleaned,
        ~cleaned["sex"].isin(_VALID_SEX),
        "unknown sex code",
    )

    # 8. Range checks per indicator
    cleaned = _drop(
        cleaned,
        _out_of_bounds(cleaned),
        "value outside plausible bounds",
    )

    # 9. Uncertainty bound consistency check (null out impossible bounds without dropping valid estimate)
    bad_low = cleaned["value_low"].notna() & (cleaned["value_low"] > cleaned["value"])
    bad_high = cleaned["value_high"].notna() & (cleaned["value_high"] < cleaned["value"])
    if bad_low.any():
        logger.warning("Cleared %d inconsistent value_low > value entries", int(bad_low.sum()))
        cleaned.loc[bad_low, "value_low"] = None
    if bad_high.any():
        logger.warning("Cleared %d inconsistent value_high < value entries", int(bad_high.sum()))
        cleaned.loc[bad_high, "value_high"] = None

    # 10. Deduplication on the natural key
    cleaned = _drop(
        cleaned,
        cleaned.duplicated(subset=_KEY_COLUMNS, keep="last"),
        "duplicate (country, indicator, year, sex); kept the last",
    )

    # 11. IQR outlier flag (Task 2.2 — flag rather than drop)
    cleaned["is_outlier"] = _flag_iqr_outliers(cleaned)

    return cleaned[
        [
            "country_iso3",
            "indicator_code",
            "year",
            "sex",
            "value",
            "value_low",
            "value_high",
            "is_outlier",
        ]
    ].reset_index(drop=True)

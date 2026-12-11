"""Service layer computing aligned per-period indicator average reports."""

from __future__ import annotations

from collections import defaultdict
from decimal import ROUND_HALF_UP, Decimal
from typing import Protocol

from app.domain import (
    CountrySeries,
    IndicatorInfo,
    Period,
    PeriodAverage,
    PeriodAverageQuery,
    PeriodAverageReport,
)
from app.errors import InvalidQueryError, UnknownIndicatorError
from app.models import Sex

DEFAULT_FIRST_YEAR = 2000
DEFAULT_LAST_YEAR = 2024
DEFAULT_PERIOD_YEARS = 5
MAX_QUERY_COUNTRIES = 20
AVERAGED_SEX = Sex.BOTH

_TWO_DECIMALS = Decimal("0.01")


class PeriodAverageRepositoryProtocol(Protocol):
    """Repository interface consumed by PeriodAverageService."""

    def find_indicator(self, code: str) -> IndicatorInfo | None: ...

    def average_by_period(
        self,
        query: PeriodAverageQuery,
        *,
        sex: Sex = Sex.BOTH,
    ) -> list[PeriodAverage]: ...


def _validate(query: PeriodAverageQuery) -> None:
    if query.period_years < 1:
        raise InvalidQueryError(f"period_years must be at least 1, got {query.period_years}")
    if query.first_year > query.last_year:
        raise InvalidQueryError(
            f"first_year {query.first_year} is after last_year {query.last_year}"
        )
    if len(query.country_iso3s) > MAX_QUERY_COUNTRIES:
        raise InvalidQueryError(
            f"at most {MAX_QUERY_COUNTRIES} countries may be requested at once, "
            f"got {len(query.country_iso3s)}"
        )


def _build_periods(first_year: int, last_year: int, period_years: int) -> tuple[Period, ...]:
    periods: list[Period] = []
    start = first_year
    while start <= last_year:
        end = min(start + period_years - 1, last_year)
        periods.append(Period(start=start, end=end))
        start += period_years
    return tuple(periods)


def _round_half_up(value: Decimal) -> Decimal:
    return value.quantize(_TWO_DECIMALS, rounding=ROUND_HALF_UP)


def _align_series(
    periods: tuple[Period, ...],
    rows: list[PeriodAverage],
) -> tuple[CountrySeries, ...]:
    """Align repository rows onto the full period grid, using None for missing buckets."""
    by_country: dict[tuple[str, str], dict[int, Decimal]] = defaultdict(dict)
    for row in rows:
        key = (row.country_name, row.country_iso3)
        by_country[key][row.period_start] = _round_half_up(row.average)

    aligned: list[CountrySeries] = []
    for (country_name, country_iso3) in sorted(by_country):
        bucket_map = by_country[(country_name, country_iso3)]
        values = tuple(bucket_map.get(p.start) for p in periods)
        aligned.append(
            CountrySeries(
                country_iso3=country_iso3,
                country_name=country_name,
                averages=values,
            )
        )
    return tuple(aligned)


class PeriodAverageService:
    """Validates period-average queries, builds buckets, and aligns country series."""

    def __init__(self, repository: PeriodAverageRepositoryProtocol) -> None:
        self._repository = repository

    def get_report(self, query: PeriodAverageQuery) -> PeriodAverageReport:
        """Compute a complete period-average report for ``query``."""
        _validate(query)
        indicator = self._repository.find_indicator(query.indicator_code)
        if indicator is None:
            raise UnknownIndicatorError(f"unknown indicator {query.indicator_code!r}")

        periods = _build_periods(query.first_year, query.last_year, query.period_years)
        rows = self._repository.average_by_period(query, sex=query.sex)
        series = _align_series(periods, rows)
        return PeriodAverageReport(indicator=indicator, periods=periods, series=series)

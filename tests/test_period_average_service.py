"""Unit tests for PeriodAverageService using an in-memory FakeRepository."""

from __future__ import annotations

from decimal import Decimal

import pytest

from app.domain import IndicatorInfo, Period, PeriodAverage, PeriodAverageQuery
from app.errors import InvalidQueryError, UnknownIndicatorError
from app.models import Sex
from app.services.period_average_service import PeriodAverageService


class FakePeriodAverageRepository:
    def __init__(
        self,
        indicator: IndicatorInfo | None,
        rows: list[PeriodAverage] | None = None,
    ) -> None:
        self._indicator = indicator
        self._rows = rows or []
        self.calls: list[tuple[PeriodAverageQuery, Sex]] = []

    def find_indicator(self, code: str) -> IndicatorInfo | None:
        if self._indicator and self._indicator.code == code:
            return self._indicator
        return None

    def average_by_period(
        self,
        query: PeriodAverageQuery,
        *,
        sex: Sex = Sex.BOTH,
    ) -> list[PeriodAverage]:
        self.calls.append((query, sex))
        return list(self._rows)


def test_get_report_builds_periods_rounds_half_up_and_fills_missing_with_none() -> None:
    indicator = IndicatorInfo("MALARIA_EST_INCIDENCE", "Malaria incidence", "per 1,000")
    rows = [
        PeriodAverage("NGA", "Nigeria", 2000, Decimal("390.125"), 5),  # half-up -> 390.13
        PeriodAverage("NGA", "Nigeria", 2010, Decimal("301.004"), 4),  # -> 301.00
        PeriodAverage("KEN", "Kenya", 2005, Decimal("85.555"), 5),     # half-up -> 85.56
    ]
    repo = FakePeriodAverageRepository(indicator, rows)
    service = PeriodAverageService(repo)

    query = PeriodAverageQuery(
        indicator_code="MALARIA_EST_INCIDENCE",
        country_iso3s=("NGA", "KEN"),
        first_year=2000,
        last_year=2013,
        period_years=5,
        sex=Sex.BOTH,
    )
    report = service.get_report(query)

    assert report.periods == (
        Period(2000, 2004),
        Period(2005, 2009),
        Period(2010, 2013),
    )
    assert [p.label for p in report.periods] == ["2000–2004", "2005–2009", "2010–2013"]
    # Countries sorted alphabetically by country_name
    assert [s.country_iso3 for s in report.series] == ["KEN", "NGA"]
    assert report.series[0].averages == (None, Decimal("85.56"), None)
    assert report.series[1].averages == (Decimal("390.13"), None, Decimal("301.00"))
    assert repo.calls == [(query, Sex.BOTH)]


def test_unknown_indicator_raises_domain_error() -> None:
    service = PeriodAverageService(FakePeriodAverageRepository(None))
    with pytest.raises(UnknownIndicatorError, match="NOPE"):
        service.get_report(PeriodAverageQuery("NOPE", ("NGA",)))


@pytest.mark.parametrize(
    "bad_query",
    [
        PeriodAverageQuery("MALARIA_EST_INCIDENCE", ("NGA",), period_years=0),
        PeriodAverageQuery("MALARIA_EST_INCIDENCE", ("NGA",), first_year=2020, last_year=2010),
        PeriodAverageQuery(
            "MALARIA_EST_INCIDENCE",
            tuple(f"C{i:02d}" for i in range(21)),
        ),
    ],
)
def test_invalid_queries_raise_invalid_query_error(bad_query: PeriodAverageQuery) -> None:
    indicator = IndicatorInfo("MALARIA_EST_INCIDENCE", "Malaria incidence", "per 1,000")
    service = PeriodAverageService(FakePeriodAverageRepository(indicator))
    with pytest.raises(InvalidQueryError):
        service.get_report(bad_query)

"""Unit tests for AnalysisService with known synthetic data (no database)."""

from __future__ import annotations

from collections.abc import Sequence

import pytest

from app.domain import (
    CountryValue,
    GroupComparisonQuery,
    IndicatorInfo,
    RelationshipQuery,
    TrendsQuery,
    YearValue,
)
from app.errors import InvalidQueryError, UnknownIndicatorError
from app.models import Sex
from app.services.analysis_service import AnalysisService


class FakeAnalysisRepository:
    def __init__(
        self,
        *,
        means: list[CountryValue] | None = None,
        yearly: list[YearValue] | None = None,
        indicators: dict[str, IndicatorInfo] | None = None,
    ) -> None:
        self._means = means or []
        self._yearly = yearly or []
        self._indicators = indicators or {
            "MALARIA_EST_INCIDENCE": IndicatorInfo("MALARIA_EST_INCIDENCE", "Malaria incidence", "per 1,000"),
            "X": IndicatorInfo("X", "Indicator X", "units"),
            "Y": IndicatorInfo("Y", "Indicator Y", "units"),
            "Z": IndicatorInfo("Z", "Control Z", "units"),
        }

    def find_indicator(self, code: str) -> IndicatorInfo | None:
        return self._indicators.get(code)

    def country_means(
        self,
        indicator_codes: Sequence[str],
        first_year: int,
        last_year: int,
        *,
        sex: Sex = Sex.BOTH,
        group_by: str = "subregion",
    ) -> list[CountryValue]:
        wanted = set(indicator_codes)
        return [r for r in self._means if r.indicator_code in wanted]

    def yearly_values(
        self,
        indicator_code: str,
        country_iso3s: Sequence[str],
        first_year: int,
        last_year: int,
        *,
        sex: Sex = Sex.BOTH,
    ) -> list[YearValue]:
        wanted = set(country_iso3s)
        return [r for r in self._yearly if r.country_iso3 in wanted]


def _group_rows(group: str, values: list[float]) -> list[CountryValue]:
    return [
        CountryValue(f"{group[:2].upper()}{i}", f"{group}-{i}", group, "MALARIA_EST_INCIDENCE", v)
        for i, v in enumerate(values)
    ]


def test_compare_two_clearly_different_subregions_uses_mann_whitney() -> None:
    means = _group_rows("West Africa", [320, 340, 360, 380, 400]) + _group_rows(
        "Southern Africa", [10, 15, 20, 25, 30]
    )
    service = AnalysisService(FakeAnalysisRepository(means=means))

    res = service.compare_groups(
        GroupComparisonQuery("MALARIA_EST_INCIDENCE", ("West Africa", "Southern Africa"))
    )
    assert res.test.name == "Mann-Whitney U"
    assert res.test.p_value < 0.05
    assert (res.groups[0].group, res.groups[0].n, res.groups[0].mean, res.groups[0].median) == (
        "West Africa",
        5,
        360.0,
        360.0,
    )


def test_compare_three_subregions_uses_kruskal_wallis() -> None:
    means = (
        _group_rows("West Africa", [310, 330, 350, 370])
        + _group_rows("East Africa", [140, 150, 160, 170])
        + _group_rows("Southern Africa", [10, 15, 20, 25])
    )
    service = AnalysisService(FakeAnalysisRepository(means=means))

    res = service.compare_groups(
        GroupComparisonQuery(
            "MALARIA_EST_INCIDENCE",
            ("West Africa", "East Africa", "Southern Africa"),
        )
    )
    assert res.test.name == "Kruskal-Wallis H"
    assert res.test.p_value < 0.05


def test_trends_recovers_exact_negative_slope_and_lists_skipped_countries() -> None:
    yearly = [
        YearValue("GHA", "Ghana", 2010 + i, 400.0 - 10.0 * i + (i % 2) * 0.2)
        for i in range(10)
    ] + [
        YearValue("SYC", "Seychelles", 2020, 0.0),  # only 1 year -> skipped
    ]
    service = AnalysisService(FakeAnalysisRepository(yearly=yearly))

    res = service.trends(TrendsQuery("MALARIA_EST_INCIDENCE", ("GHA", "SYC"), 2010, 2020))
    assert len(res.trends) == 1
    assert res.trends[0].country_iso3 == "GHA"
    assert res.trends[0].slope.value == pytest.approx(-10.0, abs=0.1)
    assert res.trends[0].slope.ci_high < 0  # clear decline
    assert res.skipped == ("SYC",)


def test_control_variable_removes_confounded_slope() -> None:
    # y depends only on confounder z; x also follows z.
    rows: list[CountryValue] = []
    for i in range(30):
        z = i / 3.0
        rows.extend(
            [
                CountryValue(f"C{i:02d}", f"Country {i}", "West Africa", "X", z + (i % 3) * 0.5),
                CountryValue(f"C{i:02d}", f"Country {i}", "West Africa", "Y", 2.0 * z + ((i * 7) % 5) * 0.1),
                CountryValue(f"C{i:02d}", f"Country {i}", "West Africa", "Z", z),
            ]
        )
    service = AnalysisService(FakeAnalysisRepository(means=rows))

    rel = service.relationship(RelationshipQuery("X", "Y", 2015, 2019, control_code="Z"))
    assert rel.slope.value > 1.5
    assert rel.controlled_slope is not None
    assert abs(rel.controlled_slope.value) < 0.2


def test_unknown_indicator_and_too_few_groups_raise_domain_errors() -> None:
    service = AnalysisService(FakeAnalysisRepository())
    with pytest.raises(UnknownIndicatorError):
        service.compare_groups(GroupComparisonQuery("BAD", ("West Africa", "East Africa")))
    with pytest.raises(InvalidQueryError):
        service.compare_groups(GroupComparisonQuery("MALARIA_EST_INCIDENCE", ("West Africa",)))

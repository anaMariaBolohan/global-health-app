"""Pydantic Data Transfer Objects (DTOs) defining the public JSON REST API contract.

DTOs isolate external clients from internal ORM models and domain dataclasses,
control numeric representation (Decimal -> JSON float), and expose only fields
needed by API consumers.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from pydantic import BaseModel

from app.domain import (
    CountryInfo,
    CountrySeries,
    CountryTrend,
    GroupComparison,
    GroupStats,
    IndicatorInfo,
    Period,
    PeriodAverageReport,
    RelationshipResult,
    SlopeEstimate,
    StatisticalTest,
    TrendsResult,
)


def _to_number(value: Decimal | None) -> float | None:
    """Convert Python Decimal to a JSON number so browser charts can plot it directly."""
    return float(value) if value is not None else None


class CountryResponse(BaseModel):
    iso3: str
    name: str
    subregion: str | None = None

    @classmethod
    def from_domain(cls, country: CountryInfo) -> CountryResponse:
        return cls(iso3=country.iso3, name=country.name, subregion=country.subregion)


class IndicatorResponse(BaseModel):
    code: str
    name: str
    category: str | None = None

    @classmethod
    def from_domain(cls, info: IndicatorInfo) -> IndicatorResponse:
        return cls(code=info.code, name=info.name, category=info.category)


class IndicatorDetailResponse(BaseModel):
    code: str
    name: str
    unit: str | None
    category: str | None = None
    description: str | None = None

    @classmethod
    def from_domain(cls, info: IndicatorInfo) -> IndicatorDetailResponse:
        return cls(
            code=info.code,
            name=info.name,
            unit=info.unit,
            category=info.category,
            description=info.description,
        )


class PeriodResponse(BaseModel):
    start: int
    end: int
    label: str

    @classmethod
    def from_domain(cls, period: Period) -> PeriodResponse:
        return cls(start=period.start, end=period.end, label=period.label)


class CountrySeriesResponse(BaseModel):
    country_iso3: str
    country_name: str
    averages: list[float | None]

    @classmethod
    def from_domain(cls, series: CountrySeries) -> CountrySeriesResponse:
        return cls(
            country_iso3=series.country_iso3,
            country_name=series.country_name,
            averages=[_to_number(val) for val in series.averages],
        )


class PeriodAveragesResponse(BaseModel):
    indicator: IndicatorDetailResponse
    periods: list[PeriodResponse]
    series: list[CountrySeriesResponse]

    @classmethod
    def from_domain(cls, report: PeriodAverageReport) -> PeriodAveragesResponse:
        return cls(
            indicator=IndicatorDetailResponse.from_domain(report.indicator),
            periods=[PeriodResponse.from_domain(p) for p in report.periods],
            series=[CountrySeriesResponse.from_domain(s) for s in report.series],
        )


# ---------------------------------------------------------------------------
# Lab 5 — Statistical analysis response DTOs
# ---------------------------------------------------------------------------


class StatisticalTestResponse(BaseModel):
    name: str
    statistic: float
    p_value: float

    @classmethod
    def from_domain(cls, test: StatisticalTest) -> StatisticalTestResponse:
        return cls(name=test.name, statistic=test.statistic, p_value=test.p_value)


class GroupStatsResponse(BaseModel):
    group: str
    n: int
    mean: float
    median: float

    @classmethod
    def from_domain(cls, stats: GroupStats) -> GroupStatsResponse:
        return cls(group=stats.group, n=stats.n, mean=stats.mean, median=stats.median)


class GroupComparisonResponse(BaseModel):
    indicator: IndicatorDetailResponse
    first_year: int
    last_year: int
    group_by: str
    groups: list[GroupStatsResponse]
    test: StatisticalTestResponse
    figure: dict[str, Any]

    @classmethod
    def from_domain(
        cls,
        comparison: GroupComparison,
        figure: dict[str, Any],
    ) -> GroupComparisonResponse:
        return cls(
            indicator=IndicatorDetailResponse.from_domain(comparison.indicator),
            first_year=comparison.first_year,
            last_year=comparison.last_year,
            group_by=comparison.group_by,
            groups=[GroupStatsResponse.from_domain(g) for g in comparison.groups],
            test=StatisticalTestResponse.from_domain(comparison.test),
            figure=figure,
        )


class SlopeEstimateResponse(BaseModel):
    value: float
    ci_low: float
    ci_high: float

    @classmethod
    def from_domain(cls, slope: SlopeEstimate) -> SlopeEstimateResponse:
        return cls(value=slope.value, ci_low=slope.ci_low, ci_high=slope.ci_high)


class CountryTrendResponse(BaseModel):
    country_iso3: str
    country_name: str
    n: int
    slope: SlopeEstimateResponse
    intercept: float

    @classmethod
    def from_domain(cls, trend: CountryTrend) -> CountryTrendResponse:
        return cls(
            country_iso3=trend.country_iso3,
            country_name=trend.country_name,
            n=trend.n,
            slope=SlopeEstimateResponse.from_domain(trend.slope),
            intercept=trend.intercept,
        )


class TrendsResponse(BaseModel):
    indicator: IndicatorDetailResponse
    first_year: int
    last_year: int
    trends: list[CountryTrendResponse]
    skipped: list[str]
    figure: dict[str, Any]

    @classmethod
    def from_domain(
        cls,
        result: TrendsResult,
        figure: dict[str, Any],
    ) -> TrendsResponse:
        return cls(
            indicator=IndicatorDetailResponse.from_domain(result.indicator),
            first_year=result.first_year,
            last_year=result.last_year,
            trends=[CountryTrendResponse.from_domain(t) for t in result.trends],
            skipped=list(result.skipped),
            figure=figure,
        )


class RelationshipResponse(BaseModel):
    x_indicator: IndicatorDetailResponse
    y_indicator: IndicatorDetailResponse
    control_indicator: IndicatorDetailResponse | None
    x_is_log10: bool
    control_is_log10: bool
    first_year: int
    last_year: int
    n: int
    pearson_r: float
    pearson_p: float
    spearman_rho: float
    spearman_p: float
    slope: SlopeEstimateResponse
    controlled_slope: SlopeEstimateResponse | None
    figure: dict[str, Any]

    @classmethod
    def from_domain(
        cls,
        result: RelationshipResult,
        figure: dict[str, Any],
    ) -> RelationshipResponse:
        return cls(
            x_indicator=IndicatorDetailResponse.from_domain(result.x_indicator),
            y_indicator=IndicatorDetailResponse.from_domain(result.y_indicator),
            control_indicator=(
                IndicatorDetailResponse.from_domain(result.control_indicator)
                if result.control_indicator is not None
                else None
            ),
            x_is_log10=result.x_is_log10,
            control_is_log10=result.control_is_log10,
            first_year=result.first_year,
            last_year=result.last_year,
            n=result.n,
            pearson_r=result.pearson_r,
            pearson_p=result.pearson_p,
            spearman_rho=result.spearman_rho,
            spearman_p=result.spearman_p,
            slope=SlopeEstimateResponse.from_domain(result.slope),
            controlled_slope=(
                SlopeEstimateResponse.from_domain(result.controlled_slope)
                if result.controlled_slope is not None
                else None
            ),
            figure=figure,
        )

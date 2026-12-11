"""Pydantic Data Transfer Objects (DTOs) defining the public JSON REST API contract.

DTOs isolate external clients from internal ORM models and domain dataclasses,
control numeric representation (Decimal -> JSON float), and expose only fields
needed by API consumers.
"""

from __future__ import annotations

from decimal import Decimal

from pydantic import BaseModel

from app.domain import (
    CountryInfo,
    CountrySeries,
    IndicatorInfo,
    Period,
    PeriodAverageReport,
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

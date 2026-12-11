"""Plain, immutable domain data classes shared across application layers.

These types keep SQLAlchemy ORM rows out of services and templates, and keep
HTTP request objects out of services and repositories.
"""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal

from app.models import Sex


@dataclass(frozen=True)
class ObservationCriteria:
    """Filters for observations; ``None`` means 'do not filter on this'."""

    country_iso3: str | None = None
    indicator_code: str | None = None
    region: str | None = None
    sex: Sex | None = None
    year_from: int | None = None
    year_to: int | None = None


@dataclass(frozen=True)
class ObservationListItem:
    """One observation joined with its country and indicator metadata, ready to display."""

    country_name: str
    country_iso3: str
    region: str | None
    subregion: str | None
    indicator_code: str
    indicator_name: str
    unit: str | None
    year: int
    sex: Sex
    value: Decimal | None
    value_low: Decimal | None = None
    value_high: Decimal | None = None
    is_outlier: bool = False


@dataclass(frozen=True)
class Option:
    """One choice inside an HTML select drop-down."""

    value: str
    label: str


@dataclass(frozen=True)
class FilterOptions:
    """All drop-down lists rendered in the observation filter form."""

    countries: list[Option]
    indicators: list[Option]
    regions: list[Option]
    sexes: list[Option]


@dataclass(frozen=True)
class CountryInfo:
    """Reference metadata for one Sub-Saharan African country."""

    iso3: str
    name: str
    region: str | None = None
    subregion: str | None = None


@dataclass(frozen=True)
class IndicatorInfo:
    """Detailed metadata for one indicator stored in the catalog."""

    code: str
    name: str
    unit: str | None
    category: str | None = None
    description: str | None = None


@dataclass(frozen=True)
class Period:
    """Inclusive year bucket used for multi-year average comparisons."""

    start: int
    end: int

    @property
    def label(self) -> str:
        return str(self.start) if self.start == self.end else f"{self.start}–{self.end}"


@dataclass(frozen=True)
class PeriodAverageQuery:
    """Parameters for computing per-country averages over fixed year buckets."""

    indicator_code: str
    country_iso3s: tuple[str, ...]
    first_year: int = 2000
    last_year: int = 2024
    period_years: int = 5
    sex: Sex = Sex.BOTH


@dataclass(frozen=True)
class PeriodAverage:
    """One aggregated row returned by PostgreSQL for a country and year bucket."""

    country_iso3: str
    country_name: str
    period_start: int
    average: Decimal
    observation_count: int


@dataclass(frozen=True)
class CountrySeries:
    """One country's aligned sequence of period averages (None where no data exists)."""

    country_iso3: str
    country_name: str
    averages: tuple[Decimal | None, ...]


@dataclass(frozen=True)
class PeriodAverageReport:
    """Complete period-average report assembled by PeriodAverageService."""

    indicator: IndicatorInfo
    periods: tuple[Period, ...]
    series: tuple[CountrySeries, ...]

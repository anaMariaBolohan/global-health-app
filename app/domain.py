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

"""PostgreSQL data access repository for observations and filter lookups."""

from __future__ import annotations

from sqlalchemy import ColumnElement, Select, func, select
from sqlalchemy.orm import Session

from app.domain import (
    CountryInfo,
    IndicatorInfo,
    ObservationCriteria,
    ObservationListItem,
    ObservationSort,
    Option,
)
from app.models import Country, Indicator, Observation, Sex

# Every sort order ends with Observation.observation_id so LIMIT/OFFSET pagination
# never repeats or skips rows on ties.
_SORT_ORDERS: dict[ObservationSort, tuple[ColumnElement[object], ...]] = {
    ObservationSort.COUNTRY_ASC: (
        Country.name,
        Observation.year.desc(),
        Indicator.code,
        Observation.sex,
        Observation.observation_id,
    ),
    ObservationSort.COUNTRY_DESC: (
        Country.name.desc(),
        Observation.year.desc(),
        Indicator.code,
        Observation.sex,
        Observation.observation_id,
    ),
    ObservationSort.YEAR_DESC: (
        Observation.year.desc(),
        Country.name,
        Indicator.code,
        Observation.observation_id,
    ),
    ObservationSort.YEAR_ASC: (
        Observation.year.asc(),
        Country.name,
        Indicator.code,
        Observation.observation_id,
    ),
    ObservationSort.VALUE_DESC: (
        Observation.value.desc().nulls_last(),
        Country.name,
        Observation.year.desc(),
        Observation.observation_id,
    ),
    ObservationSort.VALUE_ASC: (
        Observation.value.asc().nulls_last(),
        Country.name,
        Observation.year.desc(),
        Observation.observation_id,
    ),
    ObservationSort.INDICATOR_ASC: (
        Indicator.name,
        Country.name,
        Observation.year.desc(),
        Observation.observation_id,
    ),
    ObservationSort.OUTLIERS_FIRST: (
        Observation.is_outlier.desc(),
        Observation.value.desc().nulls_last(),
        Country.name,
        Observation.year.desc(),
        Observation.observation_id,
    ),
}


def _conditions(criteria: ObservationCriteria) -> list[ColumnElement[bool]]:
    """Translate non-None criteria fields into parameterized SQLAlchemy predicates."""
    conditions: list[ColumnElement[bool]] = []
    if criteria.country_iso3 is not None:
        conditions.append(Country.iso3 == criteria.country_iso3)
    if criteria.indicator_code is not None:
        conditions.append(Indicator.code == criteria.indicator_code)
    if criteria.region is not None:
        conditions.append(Country.region == criteria.region)
    if criteria.sex is not None:
        conditions.append(Observation.sex == criteria.sex.value)
    if criteria.year_from is not None:
        conditions.append(Observation.year >= criteria.year_from)
    if criteria.year_to is not None:
        conditions.append(Observation.year <= criteria.year_to)
    return conditions


def _matching_observations(criteria: ObservationCriteria) -> Select:
    """Join observation with country and indicator, applying all active filter conditions."""
    query = (
        select(
            Country.name.label("country_name"),
            Country.iso3.label("country_iso3"),
            Country.region.label("region"),
            Country.subregion.label("subregion"),
            Indicator.code.label("indicator_code"),
            Indicator.name.label("indicator_name"),
            Indicator.unit.label("unit"),
            Observation.year.label("year"),
            Observation.sex.label("sex"),
            Observation.value.label("value"),
            Observation.value_low.label("value_low"),
            Observation.value_high.label("value_high"),
            Observation.is_outlier.label("is_outlier"),
        )
        .select_from(Observation)
        .join(Country, Observation.country_iso3 == Country.iso3)
        .join(Indicator, Observation.indicator_id == Indicator.indicator_id)
    )
    conditions = _conditions(criteria)
    if conditions:
        query = query.where(*conditions)
    return query


class ObservationRepository:
    """Reads observations and the lookup values used to filter them.

    This repository never commits transactions and contains no HTTP or paging rules.
    """

    def __init__(self, session: Session) -> None:
        self._session = session

    def find(
        self,
        criteria: ObservationCriteria,
        *,
        limit: int,
        offset: int,
    ) -> list[ObservationListItem]:
        """Return one slice of matching observations in deterministic order."""
        order_by = _SORT_ORDERS.get(criteria.sort, _SORT_ORDERS[ObservationSort.COUNTRY_ASC])
        query = (
            _matching_observations(criteria)
            .order_by(*order_by)
            .limit(limit)
            .offset(offset)
        )
        return [
            ObservationListItem(
                country_name=row["country_name"],
                country_iso3=row["country_iso3"],
                region=row["region"],
                subregion=row["subregion"],
                indicator_code=row["indicator_code"],
                indicator_name=row["indicator_name"],
                unit=row["unit"],
                year=row["year"],
                sex=Sex(row["sex"]),
                value=row["value"],
                value_low=row["value_low"],
                value_high=row["value_high"],
                is_outlier=bool(row["is_outlier"]),
            )
            for row in self._session.execute(query).mappings()
        ]

    def count(self, criteria: ObservationCriteria) -> int:
        """Return the total number of observations matching ``criteria``."""
        query = select(func.count()).select_from(
            _matching_observations(criteria).subquery()
        )
        return int(self._session.scalar(query) or 0)

    def list_countries(self) -> list[Option]:
        """Return all countries ordered alphabetically as drop-down options."""
        query = select(Country.iso3, Country.name).order_by(Country.name)
        return [
            Option(value=iso3, label=f"{name} ({iso3})")
            for iso3, name in self._session.execute(query).all()
        ]

    def list_country_infos(
        self,
        *,
        region: str | None = None,
        subregion: str | None = None,
    ) -> list[CountryInfo]:
        """Return country metadata records, optionally filtered by region or subregion."""
        query = select(
            Country.iso3, Country.name, Country.region, Country.subregion
        ).order_by(Country.name)
        if region is not None:
            query = query.where(Country.region == region)
        if subregion is not None:
            query = query.where(Country.subregion == subregion)
        return [
            CountryInfo(iso3=row.iso3, name=row.name, region=row.region, subregion=row.subregion)
            for row in self._session.execute(query).all()
        ]

    def list_indicators(self) -> list[Option]:
        """Return all indicators ordered by name as drop-down options."""
        query = select(Indicator.code, Indicator.name).order_by(Indicator.name)
        return [
            Option(value=code, label=f"{name} [{code}]")
            for code, name in self._session.execute(query).all()
        ]

    def list_indicator_infos(self) -> list[IndicatorInfo]:
        """Return full indicator metadata ordered alphabetically by name."""
        query = select(
            Indicator.code,
            Indicator.name,
            Indicator.unit,
            Indicator.category,
            Indicator.description,
        ).order_by(Indicator.name)
        return [
            IndicatorInfo(
                code=row.code,
                name=row.name,
                unit=row.unit,
                category=row.category,
                description=row.description,
            )
            for row in self._session.execute(query).all()
        ]

    def find_indicator(self, code: str) -> IndicatorInfo | None:
        """Look up one indicator by its unique code, returning None if absent."""
        query = select(
            Indicator.code,
            Indicator.name,
            Indicator.unit,
            Indicator.category,
            Indicator.description,
        ).where(Indicator.code == code)
        row = self._session.execute(query).first()
        if row is None:
            return None
        return IndicatorInfo(
            code=row.code,
            name=row.name,
            unit=row.unit,
            category=row.category,
            description=row.description,
        )

    def list_regions(self) -> list[Option]:
        """Return distinct non-null regions ordered alphabetically."""
        query = (
            select(Country.region)
            .where(Country.region.is_not(None))
            .distinct()
            .order_by(Country.region)
        )
        return [
            Option(value=region, label=region)
            for region in self._session.scalars(query).all()
        ]

    def list_subregions(self) -> list[str]:
        """Return distinct non-null Sub-Saharan African subregions ordered alphabetically."""
        query = (
            select(Country.subregion)
            .where(Country.subregion.is_not(None))
            .distinct()
            .order_by(Country.subregion)
        )
        return list(self._session.scalars(query).all())

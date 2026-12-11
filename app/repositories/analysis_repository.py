"""PostgreSQL repository computing country-level means and yearly series for Lab 5."""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.domain import CountryValue, IndicatorInfo, YearValue
from app.models import Country, Indicator, Observation, Sex

_GROUP_COLUMNS = {
    "subregion": Country.subregion,
    "income_group": Country.income_group,
    "region": Country.region,
}


class AnalysisRepository:
    """Reads country-averaged and yearly indicator data from PostgreSQL."""

    def __init__(self, session: Session) -> None:
        self._session = session

    def find_indicator(self, code: str) -> IndicatorInfo | None:
        stmt = select(
            Indicator.code,
            Indicator.name,
            Indicator.unit,
            Indicator.category,
            Indicator.description,
        ).where(Indicator.code == code)
        row = self._session.execute(stmt).first()
        if row is None:
            return None
        return IndicatorInfo(
            code=row.code,
            name=row.name,
            unit=row.unit,
            category=row.category,
            description=row.description,
        )

    def country_means(
        self,
        indicator_codes: Sequence[str],
        first_year: int,
        last_year: int,
        *,
        sex: Sex = Sex.BOTH,
        group_by: str = "subregion",
    ) -> list[CountryValue]:
        """Compute one mean value per (country, indicator) over [first_year, last_year]."""
        if not indicator_codes:
            return []

        group_col = _GROUP_COLUMNS.get(group_by, Country.subregion)

        stmt = (
            select(
                Country.iso3.label("country_iso3"),
                Country.name.label("country_name"),
                group_col.label("group"),
                Indicator.code.label("indicator_code"),
                func.avg(Observation.value).label("value"),
            )
            .select_from(Observation)
            .join(Country, Observation.country_iso3 == Country.iso3)
            .join(Indicator, Observation.indicator_id == Indicator.indicator_id)
            .where(
                Indicator.code.in_(indicator_codes),
                Observation.year.between(first_year, last_year),
                Observation.sex == sex.value,
                Observation.value.is_not(None),
            )
            .group_by(Country.iso3, Country.name, group_col, Indicator.code)
            .order_by(Country.name, Indicator.code)
        )

        return [
            CountryValue(
                country_iso3=row.country_iso3,
                country_name=row.country_name,
                group=row.group,
                indicator_code=row.indicator_code,
                value=float(row.value),
            )
            for row in self._session.execute(stmt).all()
        ]

    def yearly_values(
        self,
        indicator_code: str,
        country_iso3s: Sequence[str],
        first_year: int,
        last_year: int,
        *,
        sex: Sex = Sex.BOTH,
    ) -> list[YearValue]:
        """Return yearly non-null values for one indicator across selected countries."""
        if not country_iso3s:
            return []

        stmt = (
            select(
                Country.iso3.label("country_iso3"),
                Country.name.label("country_name"),
                Observation.year.label("year"),
                Observation.value.label("value"),
            )
            .select_from(Observation)
            .join(Country, Observation.country_iso3 == Country.iso3)
            .join(Indicator, Observation.indicator_id == Indicator.indicator_id)
            .where(
                Indicator.code == indicator_code,
                Observation.country_iso3.in_(country_iso3s),
                Observation.year.between(first_year, last_year),
                Observation.sex == sex.value,
                Observation.value.is_not(None),
            )
            .order_by(Country.name, Observation.year)
        )

        return [
            YearValue(
                country_iso3=row.country_iso3,
                country_name=row.country_name,
                year=int(row.year),
                value=float(row.value),
            )
            for row in self._session.execute(stmt).all()
        ]

"""PostgreSQL integration tests for PeriodAverageRepository."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy.orm import Session

from app.domain import PeriodAverageQuery
from app.models import Sex
from app.repositories.period_average_repository import PeriodAverageRepository


def test_average_by_period_groups_and_averages_in_postgresql(
    seeded_session: Session,
) -> None:
    repo = PeriodAverageRepository(seeded_session)
    # Seeded KEN MALARIA_EST_INCIDENCE: 2021 -> 68.20, 2022 -> 65.40 (avg = 66.80)
    # Seeded NGA MALARIA_EST_INCIDENCE: 2020 -> 304.37, 2022 -> 299.00 (avg = 301.685)
    query = PeriodAverageQuery(
        indicator_code="MALARIA_EST_INCIDENCE",
        country_iso3s=("NGA", "KEN"),
        first_year=2020,
        last_year=2024,
        period_years=5,
        sex=Sex.BOTH,
    )

    rows = repo.average_by_period(query, sex=Sex.BOTH)
    assert len(rows) == 2
    assert rows[0].country_iso3 == "KEN"
    assert rows[0].period_start == 2020
    assert rows[0].observation_count == 2
    assert round(rows[0].average, 2) == Decimal("66.80")

    assert rows[1].country_iso3 == "NGA"
    assert rows[1].period_start == 2020
    assert rows[1].observation_count == 2
    assert round(rows[1].average, 3) == Decimal("301.685")


def test_average_by_period_respects_sex_filter(seeded_session: Session) -> None:
    repo = PeriodAverageRepository(seeded_session)
    # Seeded ROU NY.GDP.PCAP.CD: 2020 MLE = 13000, FMLE = 12500
    query = PeriodAverageQuery(
        indicator_code="NY.GDP.PCAP.CD",
        country_iso3s=("ROU",),
        first_year=2020,
        last_year=2024,
        period_years=5,
        sex=Sex.MALE,
    )

    rows = repo.average_by_period(query, sex=Sex.MALE)
    assert len(rows) == 1
    assert rows[0].country_iso3 == "ROU"
    assert rows[0].observation_count == 1
    assert rows[0].average == Decimal("13000.0000")

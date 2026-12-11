"""REST controller tests for GET /api/indicators/{code}/period-averages."""

from __future__ import annotations

from decimal import Decimal

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.dependencies import get_period_average_service
from app.domain import (
    CountrySeries,
    IndicatorInfo,
    Period,
    PeriodAverageQuery,
    PeriodAverageReport,
)
from app.errors import InvalidQueryError, UnknownIndicatorError
from app.models import Sex
from app.repositories.period_average_repository import PeriodAverageRepository
from app.services.period_average_service import PeriodAverageService

URL = "/api/indicators/MALARIA_EST_INCIDENCE/period-averages"


class FakePeriodAverageService:
    def __init__(self, outcome: PeriodAverageReport | Exception) -> None:
        self._outcome = outcome
        self.received_queries: list[PeriodAverageQuery] = []

    def get_report(self, query: PeriodAverageQuery) -> PeriodAverageReport:
        self.received_queries.append(query)
        if isinstance(self._outcome, Exception):
            raise self._outcome
        return self._outcome


@pytest.mark.parametrize(
    ("error", "status_code"),
    [
        (UnknownIndicatorError("unknown indicator 'BAD_CODE'"), 404),
        (InvalidQueryError("first_year 2020 is after last_year 2010"), 422),
    ],
)
def test_service_errors_become_http_errors(
    app: FastAPI,
    client: TestClient,
    error: Exception,
    status_code: int,
) -> None:
    app.dependency_overrides[get_period_average_service] = lambda: FakePeriodAverageService(error)

    response = client.get(URL, params={"country": "NGA"})
    assert response.status_code == status_code
    assert response.json() == {"detail": str(error)}


def test_averages_are_serialized_as_json_numbers_and_countries_deduplicated(
    app: FastAPI,
    client: TestClient,
) -> None:
    report = PeriodAverageReport(
        indicator=IndicatorInfo("MALARIA_EST_INCIDENCE", "Malaria incidence", "per 1,000"),
        periods=(Period(2000, 2004), Period(2005, 2009)),
        series=(
            CountrySeries("NGA", "Nigeria", (Decimal("390.13"), None)),
        ),
    )
    fake = FakePeriodAverageService(report)
    app.dependency_overrides[get_period_average_service] = lambda: fake

    response = client.get(
        f"{URL}?country=nga&country=KEN&country=NGA&first_year=2000&last_year=2009&period_years=5&sex=MLE"
    )
    assert response.status_code == 200
    body = response.json()

    # Averages must be JSON numbers (float/int), never strings
    assert body["series"][0]["averages"] == [390.13, None]
    assert isinstance(body["series"][0]["averages"][0], float)
    assert fake.received_queries[0].country_iso3s == ("NGA", "KEN")
    assert fake.received_queries[0].sex is Sex.MALE


def test_period_years_below_one_rejected_by_fastapi_with_422(
    app: FastAPI,
    client: TestClient,
) -> None:
    app.dependency_overrides[get_period_average_service] = lambda: FakePeriodAverageService(
        InvalidQueryError("unused")
    )
    assert client.get(f"{URL}?period_years=0").status_code == 422


def test_full_stack_period_averages_against_postgresql(
    app: FastAPI,
    client: TestClient,
    seeded_session: Session,
) -> None:
    app.dependency_overrides[get_period_average_service] = lambda: PeriodAverageService(
        PeriodAverageRepository(seeded_session)
    )

    resp = client.get(
        f"{URL}?country=KEN&country=NGA&first_year=2020&last_year=2024&period_years=5"
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["indicator"]["code"] == "MALARIA_EST_INCIDENCE"
    assert data["periods"] == [{"start": 2020, "end": 2024, "label": "2020–2024"}]
    assert data["series"] == [
        {"country_iso3": "KEN", "country_name": "Kenya", "averages": [66.8]},
        {"country_iso3": "NGA", "country_name": "Nigeria", "averages": [301.69]},
    ]

"""Presentation controller tests for GET / using TestClient and dependency_overrides."""

from __future__ import annotations

from decimal import Decimal

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.dependencies import get_observation_service
from app.domain import ObservationCriteria, ObservationListItem, Option
from app.models import Sex
from app.repositories.observation_repository import ObservationRepository
from app.services.observation_service import ObservationService


def _use_paged_repo(app: FastAPI, repository: ObservationRepository, page_size: int = 4) -> None:
    app.dependency_overrides[get_observation_service] = lambda: ObservationService(
        repository, page_size=page_size
    )


def test_get_observations_paginates_seeded_rows(
    app: FastAPI,
    client: TestClient,
    repository: ObservationRepository,
) -> None:
    _use_paged_repo(app, repository, page_size=4)

    r1 = client.get("/")
    assert r1.status_code == 200
    assert "9</strong> rows" in r1.text
    assert "page <strong>1</strong> of <strong>3</strong>" in r1.text
    assert "page=2" in r1.text
    assert ">Previous<" not in r1.text

    r2 = client.get("/?page=2")
    assert r2.status_code == 200
    assert "page=1" in r2.text
    assert "page=3" in r2.text

    r3 = client.get("/?page=3")
    assert r3.status_code == 200
    assert "page=2" in r3.text
    assert ">Next<" not in r3.text


def test_region_filter_is_kept_in_selected_option_and_pagination_link(
    app: FastAPI,
    client: TestClient,
    repository: ObservationRepository,
) -> None:
    _use_paged_repo(app, repository, page_size=4)

    resp = client.get("/?region=Sub-Saharan+Africa")
    assert resp.status_code == 200
    # 6 seeded observations belong to Sub-Saharan Africa (3 KEN + 3 NGA) -> 2 pages of 4
    assert "6</strong> rows" in resp.text
    assert "page <strong>1</strong> of <strong>2</strong>" in resp.text
    tbody = resp.text.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert "France (FRA)" not in tbody
    assert "Kenya (KEN)" in tbody
    assert "region=Sub-Saharan+Africa&amp;page=2" in resp.text


def test_invalid_year_query_is_ignored_instead_of_422(
    app: FastAPI,
    client: TestClient,
    repository: ObservationRepository,
) -> None:
    _use_paged_repo(app, repository, page_size=4)

    resp = client.get("/?year_from=abc&year_to=")
    assert resp.status_code == 200
    assert "9</strong> rows" in resp.text


def test_page_zero_returns_422(
    app: FastAPI,
    client: TestClient,
    repository: ObservationRepository,
) -> None:
    _use_paged_repo(app, repository, page_size=4)

    resp = client.get("/?page=0")
    assert resp.status_code == 422


def test_sex_filter_shows_exact_matching_row_and_ignores_unknown_code(
    app: FastAPI,
    client: TestClient,
    repository: ObservationRepository,
) -> None:
    _use_paged_repo(app, repository, page_size=4)

    # Task 3.3 check: sex=MLE&country=ROU returns exactly one row
    resp = client.get("/?sex=MLE&country=ROU")
    assert resp.status_code == 200
    assert "1</strong> rows" in resp.text
    tbody = resp.text.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert "Romania (ROU)" in tbody
    assert "<td>MLE</td>" in tbody
    assert "<td>FMLE</td>" not in tbody

    # Unknown sex code is ignored rather than returning HTTP 422
    resp_invalid = client.get("/?sex=UNKNOWN")
    assert resp_invalid.status_code == 200
    assert "9</strong> rows" in resp_invalid.text


def test_sort_filter_applies_order_persists_in_pagination_and_ignores_unknown(
    app: FastAPI,
    client: TestClient,
    repository: ObservationRepository,
) -> None:
    _use_paged_repo(app, repository, page_size=4)

    resp = client.get("/?sort=country_desc")
    assert resp.status_code == 200
    assert 'value="country_desc"' in resp.text
    assert "sort=country_desc&amp;page=2" in resp.text
    tbody = resp.text.split("<tbody>", 1)[1].split("</tbody>", 1)[0]
    assert tbody.index("Romania (ROU)") < tbody.index("Nigeria (NGA)")

    resp_bad = client.get("/?sort=not_a_real_sort")
    assert resp_bad.status_code == 200
    assert "9</strong> rows" in resp_bad.text


def test_template_autoescapes_html_in_values(app: FastAPI, client: TestClient) -> None:
    class _XssRepo:
        def find(self, criteria: ObservationCriteria, *, limit: int, offset: int) -> list[ObservationListItem]:
            return [
                ObservationListItem(
                    country_name="<script>alert(1)</script>",
                    country_iso3="XSS",
                    region=None,
                    subregion=None,
                    indicator_code="TEST",
                    indicator_name="Test",
                    unit=None,
                    year=2024,
                    sex=Sex.BOTH,
                    value=Decimal("1.00"),
                )
            ]

        def count(self, criteria: ObservationCriteria) -> int:
            return 1

        def list_countries(self) -> list[Option]:
            return []

        def list_indicators(self) -> list[Option]:
            return []

        def list_regions(self) -> list[Option]:
            return []

    app.dependency_overrides[get_observation_service] = lambda: ObservationService(_XssRepo())

    resp = client.get("/")
    assert resp.status_code == 200
    assert "<script>alert(1)</script>" not in resp.text
    assert "&lt;script&gt;alert(1)&lt;/script&gt;" in resp.text

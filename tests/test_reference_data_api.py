"""Full-stack tests for reference lookup REST endpoints and OpenAPI schema visibility."""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.dependencies import get_observation_service
from app.repositories.observation_repository import ObservationRepository
from app.services.observation_service import ObservationService


def _wire_seeded_service(app: FastAPI, repository: ObservationRepository) -> None:
    app.dependency_overrides[get_observation_service] = lambda: ObservationService(repository)


def test_list_regions_and_subregions(
    app: FastAPI,
    client: TestClient,
    repository: ObservationRepository,
) -> None:
    _wire_seeded_service(app, repository)

    r_regions = client.get("/api/regions")
    assert r_regions.status_code == 200
    assert r_regions.json() == ["Europe & Central Asia", "Sub-Saharan Africa"]

    r_sub = client.get("/api/subregions")
    assert r_sub.status_code == 200
    assert r_sub.json() == ["East Africa", "West Africa"]


def test_list_countries_all_and_filtered(
    app: FastAPI,
    client: TestClient,
    repository: ObservationRepository,
) -> None:
    _wire_seeded_service(app, repository)

    r_all = client.get("/api/countries")
    assert r_all.status_code == 200
    assert [c["iso3"] for c in r_all.json()] == ["FRA", "KEN", "NGA", "ROU"]

    r_ssa = client.get("/api/countries", params={"region": "Sub-Saharan Africa"})
    assert r_ssa.status_code == 200
    assert r_ssa.json() == [
        {"iso3": "KEN", "name": "Kenya", "subregion": "East Africa"},
        {"iso3": "NGA", "name": "Nigeria", "subregion": "West Africa"},
    ]

    r_west = client.get("/api/countries", params={"subregion": "West Africa"})
    assert r_west.status_code == 200
    assert [c["iso3"] for c in r_west.json()] == ["NGA"]


def test_list_and_get_single_indicator(
    app: FastAPI,
    client: TestClient,
    repository: ObservationRepository,
) -> None:
    _wire_seeded_service(app, repository)

    r_list = client.get("/api/indicators")
    assert r_list.status_code == 200
    assert [i["code"] for i in r_list.json()] == ["NY.GDP.PCAP.CD", "MALARIA_EST_INCIDENCE"]

    r_one = client.get("/api/indicators/MALARIA_EST_INCIDENCE")
    assert r_one.status_code == 200
    assert r_one.json()["code"] == "MALARIA_EST_INCIDENCE"
    assert r_one.json()["unit"] == "cases per 1,000 population at risk per year"
    assert r_one.json()["category"] == "burden"

    r_missing = client.get("/api/indicators/DOES_NOT_EXIST")
    assert r_missing.status_code == 404
    assert "DOES_NOT_EXIST" in r_missing.json()["detail"]


def test_openapi_publishes_json_routes_only(client: TestClient) -> None:
    r_schema = client.get("/api/openapi.json")
    assert r_schema.status_code == 200
    paths = set(r_schema.json()["paths"].keys())

    assert "/api/regions" in paths
    assert "/api/countries" in paths
    assert "/api/indicators" in paths
    assert "/api/indicators/{indicator_code}" in paths
    # HTML pages and action routes must be excluded from OpenAPI
    assert "/" not in paths
    assert "/actions/load" not in paths
    assert "/actions/extract" not in paths

    assert client.get("/api/docs").status_code == 200

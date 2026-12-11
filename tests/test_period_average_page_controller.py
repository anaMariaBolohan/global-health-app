"""Tests verifying the /period-averages CSR page shell and static ES modules."""

from __future__ import annotations

from fastapi.testclient import TestClient


def test_period_averages_page_shell_served_without_database(client: TestClient) -> None:
    # Safety-net client forbids get_db(); this proves the page shell needs no DB query.
    resp = client.get("/period-averages")
    assert resp.status_code == 200
    assert 'id="indicator"' in resp.text
    assert 'id="averages-chart"' in resp.text
    assert 'id="averages-table"' in resp.text
    assert "chart.umd.min.js" in resp.text
    assert "period-averages-page.js" in resp.text


def test_period_averages_page_excluded_from_openapi(client: TestClient) -> None:
    paths = client.get("/api/openapi.json").json()["paths"]
    assert "/period-averages" not in paths


def test_all_four_client_js_modules_are_served(client: TestClient) -> None:
    for filename in (
        "api-client.js",
        "period-averages-model.js",
        "period-averages-view.js",
        "period-averages-page.js",
    ):
        resp = client.get(f"/static/js/{filename}")
        assert resp.status_code == 200, filename
        assert "javascript" in resp.headers.get("content-type", "")

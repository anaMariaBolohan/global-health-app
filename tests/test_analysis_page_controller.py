"""Tests verifying the /analysis CSR page shell, Plotly URL, and static ES modules."""

from __future__ import annotations

from fastapi.testclient import TestClient
from plotly.offline import get_plotlyjs_version


def test_analysis_page_shell_served_without_database(client: TestClient) -> None:
    resp = client.get("/analysis")
    assert resp.status_code == 200
    assert 'data-analysis="groups"' in resp.text
    assert 'data-analysis="trends"' in resp.text
    assert 'data-analysis="relationship"' in resp.text
    assert f"plotly-{get_plotlyjs_version()}.min.js" in resp.text
    assert "analysis-page.js" in resp.text
    assert "MALARIA_EST_INCIDENCE" in resp.text


def test_analysis_page_excluded_from_openapi(client: TestClient) -> None:
    paths = client.get("/api/openapi.json").json()["paths"]
    assert "/analysis" not in paths


def test_analysis_client_js_modules_are_served(client: TestClient) -> None:
    for filename in (
        "dom.js",
        "format.js",
        "api-client.js",
        "analysis-model.js",
        "analysis-view.js",
        "analysis-page.js",
    ):
        resp = client.get(f"/static/js/{filename}")
        assert resp.status_code == 200, filename
        assert "javascript" in resp.headers.get("content-type", "")

"""Tests verifying the /classification CSR page shell, Plotly URL, and static ES modules."""

from __future__ import annotations

from fastapi.testclient import TestClient
from plotly.offline import get_plotlyjs_version


def test_classification_page_shell_served_without_database(client: TestClient) -> None:
    resp = client.get("/classification")
    assert resp.status_code == 200
    assert 'id="classification-form"' in resp.text
    assert 'id="algorithm-params"' in resp.text
    assert 'id="history-table"' in resp.text
    assert 'id="comparison-chart"' in resp.text
    assert f"plotly-{get_plotlyjs_version()}.min.js" in resp.text
    assert "classification-page.js" in resp.text


def test_classification_page_excluded_from_openapi(client: TestClient) -> None:
    paths = client.get("/api/openapi.json").json()["paths"]
    assert "/classification" not in paths


def test_classification_client_js_modules_are_served(client: TestClient) -> None:
    for filename in (
        "classification-model.js",
        "classification-view.js",
        "classification-page.js",
    ):
        resp = client.get(f"/static/js/{filename}")
        assert resp.status_code == 200, filename
        assert "javascript" in resp.headers.get("content-type", "")

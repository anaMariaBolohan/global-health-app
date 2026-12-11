"""REST API tests for /api/ml/algorithms and /api/ml/classification/evaluations."""

from __future__ import annotations

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from app.dependencies import get_classification_service
from app.services.classification_service import ClassificationService
from tests.synthetic_countries import SyntheticAnalysisRepository


@pytest.fixture()
def ml_client(app) -> Iterator[TestClient]:
    service = ClassificationService(SyntheticAnalysisRepository(n_countries=60, seed=42))
    app.dependency_overrides[get_classification_service] = lambda: service
    yield TestClient(app)
    app.dependency_overrides.pop(get_classification_service, None)


def test_list_algorithms_needs_no_database_and_returns_metadata(
    client: TestClient,
) -> None:
    resp = client.get("/api/ml/algorithms")
    assert resp.status_code == 200
    body = resp.json()
    keys = [algo["key"] for algo in body]
    assert keys == ["dummy", "knn", "svm"]
    knn = next(algo for algo in body if algo["key"] == "knn")
    assert knn["tuned_parameter"] == "n_neighbors"
    assert [p["name"] for p in knn["parameters"]] == ["n_neighbors", "weights", "metric"]


def test_evaluate_knn_holdout_and_nested_cv(ml_client: TestClient) -> None:
    resp = ml_client.post(
        "/api/ml/classification/evaluations",
        json={
            "algorithm": "knn",
            "parameters": {"n_neighbors": 3, "weights": "distance"},
            "validation": "holdout",
            "test_size": 0.25,
        },
    )
    assert resp.status_code == 200
    data = resp.json()
    assert data["algorithm"] == "knn"
    assert data["n_total"] == 60
    assert data["n_evaluated"] == 15
    assert data["best_parameters"] is None
    assert data["metrics"]["accuracy"] > 0.8

    nested = ml_client.post(
        "/api/ml/classification/evaluations",
        json={
            "algorithm": "svm",
            "validation": "nested",
            "tuning_values": [0.1, 1.0, 10.0],
            "inner_folds": 3,
        },
    )
    assert nested.status_code == 200
    nested_data = nested.json()
    assert nested_data["n_evaluated"] == 60
    assert nested_data["best_parameters"]["C"] in (0.1, 1.0, 10.0)


@pytest.mark.parametrize(
    ("payload", "expected_status"),
    [
        # Service-layer DomainError -> 404 / 422
        ({"algorithm": "unknown_algo"}, 404),
        ({"algorithm": "knn", "feature_codes": ["NO_SUCH_IND"]}, 404),
        ({"algorithm": "knn", "parameters": {"n_neighbors": 0}}, 422),
        ({"algorithm": "knn", "parameters": {"bogus": 1}}, 422),
        ({"algorithm": "knn", "feature_codes": ["MALARIA_EST_INCIDENCE"]}, 422),
        ({"algorithm": "dummy", "validation": "nested"}, 422),
        # Pydantic schema validation -> 422
        ({"algorithm": "knn", "validation": "kfold"}, 422),
        ({"algorithm": "knn", "test_size": 0.9}, 422),
        ({"algorithm": "knn", "imputer_strategy": "zero"}, 422),
        ({"algorithm": "knn", "inner_folds": 1}, 422),
        ({"algorithm": "knn", "scoring": "roc_auc"}, 422),
    ],
)
def test_classification_validation_errors(
    ml_client: TestClient,
    payload: dict[str, object],
    expected_status: int,
) -> None:
    resp = ml_client.post("/api/ml/classification/evaluations", json=payload)
    assert resp.status_code == expected_status

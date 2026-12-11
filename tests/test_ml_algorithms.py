"""Unit tests for the ML algorithm registry, parameter specs, and pipelines."""

from __future__ import annotations

import pytest

from app.errors import InvalidQueryError, UnknownAlgorithmError
from app.ml.algorithms import ALGORITHMS, build_pipeline, get_algorithm


def test_get_algorithm_returns_registered_and_rejects_unknown() -> None:
    assert set(ALGORITHMS) == {"dummy", "knn", "svm"}
    assert get_algorithm("knn").key == "knn"
    with pytest.raises(UnknownAlgorithmError):
        get_algorithm("random_forest")


def test_algorithm_parse_fills_defaults_and_rejects_unknown_parameters() -> None:
    knn = get_algorithm("knn")
    parsed = knn.parse({"n_neighbors": 7})
    assert parsed == {"n_neighbors": 7, "weights": "uniform", "metric": "euclidean"}

    with pytest.raises(InvalidQueryError, match="Unknown parameter"):
        knn.parse({"leaf_size": 30})


@pytest.mark.parametrize(
    ("algo_key", "raw_params"),
    [
        ("knn", {"n_neighbors": 0}),
        ("knn", {"n_neighbors": 99}),
        ("knn", {"n_neighbors": True}),
        ("knn", {"n_neighbors": 3.5}),
        ("knn", {"weights": "inverse"}),
        ("svm", {"C": 0.0}),
        ("svm", {"C": False}),
        ("svm", {"kernel": "poly"}),
    ],
)
def test_parameter_validation_rejects_invalid_values(
    algo_key: str, raw_params: dict[str, object]
) -> None:
    algo = get_algorithm(algo_key)
    with pytest.raises(InvalidQueryError):
        algo.parse(raw_params)


def test_build_pipeline_toggles_standard_scaler() -> None:
    algo = get_algorithm("svm")
    params = algo.parse({})

    scaled = build_pipeline(algo, params, imputer_strategy="median", scale=True)
    assert list(scaled.named_steps) == ["imputer", "scaler", "model"]

    unscaled = build_pipeline(algo, params, imputer_strategy="mean", scale=False)
    assert list(unscaled.named_steps) == ["imputer", "model"]

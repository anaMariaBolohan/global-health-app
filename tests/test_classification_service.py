"""Service-layer tests for ClassificationService using synthetic countries."""

from __future__ import annotations

import pytest

from app.domain import ClassificationRequest
from app.errors import InvalidQueryError, UnknownAlgorithmError, UnknownIndicatorError
from app.services.classification_service import (
    DEFAULT_FEATURES,
    ClassificationService,
)
from tests.synthetic_countries import SyntheticAnalysisRepository


@pytest.fixture()
def service() -> ClassificationService:
    return ClassificationService(SyntheticAnalysisRepository(n_countries=180, seed=123))


def test_dummy_baseline_has_zero_sensitivity_and_none_precision(
    service: ClassificationService,
) -> None:
    res = service.evaluate(
        ClassificationRequest(
            algorithm="dummy",
            parameters={},
            feature_codes=DEFAULT_FEATURES,
            validation="holdout",
        )
    )
    assert res.algorithm == "dummy"
    assert res.n_total == 180
    assert res.metrics.sensitivity == 0.0
    assert res.metrics.precision is None
    assert res.best_parameters is None


@pytest.mark.parametrize("algorithm", ["knn", "svm"])
def test_knn_and_svm_beat_dummy_baseline_on_holdout_and_loo(
    service: ClassificationService, algorithm: str
) -> None:
    dummy = service.evaluate(
        ClassificationRequest(
            algorithm="dummy",
            parameters={},
            feature_codes=DEFAULT_FEATURES,
            validation="holdout",
        )
    )
    model_holdout = service.evaluate(
        ClassificationRequest(
            algorithm=algorithm,
            parameters={},
            feature_codes=DEFAULT_FEATURES,
            validation="holdout",
        )
    )
    assert model_holdout.metrics.accuracy is not None
    assert dummy.metrics.accuracy is not None
    assert model_holdout.metrics.accuracy > dummy.metrics.accuracy + 0.2
    assert model_holdout.metrics.sensitivity is not None
    assert model_holdout.metrics.sensitivity > 0.8

    model_loo = service.evaluate(
        ClassificationRequest(
            algorithm=algorithm,
            parameters={},
            feature_codes=DEFAULT_FEATURES,
            validation="loo",
        )
    )
    assert model_loo.n_evaluated == 180
    assert len(model_loo.predictions) == 180
    assert model_loo.metrics.accuracy is not None
    assert model_loo.metrics.accuracy > 0.85


def test_nested_cv_returns_best_parameters_and_high_accuracy() -> None:
    small_service = ClassificationService(
        SyntheticAnalysisRepository(n_countries=45, seed=7)
    )
    res = small_service.evaluate(
        ClassificationRequest(
            algorithm="knn",
            parameters={},
            feature_codes=DEFAULT_FEATURES,
            validation="nested",
            tuning_values=(1, 3, 5, 7),
            inner_folds=3,
            scoring="balanced_accuracy",
        )
    )
    assert res.validation == "nested"
    assert res.n_evaluated == 45
    assert res.best_parameters is not None
    assert res.best_parameters["n_neighbors"] in (1, 3, 5, 7)
    assert res.metrics.accuracy is not None
    assert res.metrics.accuracy > 0.8


def test_classification_error_cases(service: ClassificationService) -> None:
    with pytest.raises(UnknownAlgorithmError):
        service.evaluate(
            ClassificationRequest(
                algorithm="xgboost",
                parameters={},
                feature_codes=DEFAULT_FEATURES,
            )
        )

    with pytest.raises(UnknownIndicatorError):
        service.evaluate(
            ClassificationRequest(
                algorithm="knn",
                parameters={},
                feature_codes=("DOES_NOT_EXIST",),
            )
        )

    with pytest.raises(InvalidQueryError, match="cannot be used as an input feature"):
        service.evaluate(
            ClassificationRequest(
                algorithm="knn",
                parameters={},
                feature_codes=("MALARIA_EST_INCIDENCE",),
            )
        )

    with pytest.raises(InvalidQueryError, match="same class"):
        service.evaluate(
            ClassificationRequest(
                algorithm="knn",
                parameters={},
                feature_codes=DEFAULT_FEATURES,
                threshold=5000.0,
            )
        )

    with pytest.raises(InvalidQueryError, match="no tunable hyperparameter"):
        service.evaluate(
            ClassificationRequest(
                algorithm="dummy",
                parameters={},
                feature_codes=DEFAULT_FEATURES,
                validation="nested",
            )
        )

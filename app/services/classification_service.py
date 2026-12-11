"""Supervised binary classification service for malaria incidence reduction."""

from __future__ import annotations

import time
from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.model_selection import (
    GridSearchCV,
    LeaveOneOut,
    StratifiedKFold,
    cross_val_predict,
    train_test_split,
)

from app.domain import (
    ClassificationEvaluation,
    ClassificationRequest,
    CountryPrediction,
    Sex,
)
from app.errors import InvalidQueryError, UnknownIndicatorError
from app.ml.algorithms import (
    ALGORITHMS,
    Algorithm,
    ParamValue,
    build_pipeline,
    get_algorithm,
)
from app.ml.metrics import binary_metrics
from app.repositories.analysis_repository import AnalysisRepository
from app.services.analysis_table import LOG10_INDICATORS, analysis_table, apply_log10

TARGET_INDICATOR = "MALARIA_EST_INCIDENCE"
START_PERIOD = (2000, 2004)
END_PERIOD = (2015, 2019)
DEFAULT_FEATURES: tuple[str, ...] = (
    "SH.XPD.CHEX.GD.ZS",
    "SP.DYN.IMRT.IN",
    "NY.GDP.PCAP.CD",
)

ALLOWED_IMPUTERS = frozenset({"median", "mean"})
ALLOWED_VALIDATIONS = frozenset({"holdout", "loo", "nested"})
ALLOWED_SCORINGS = frozenset({"accuracy", "recall", "balanced_accuracy"})
MIN_COUNTRIES = 6


@dataclass(frozen=True)
class _Dataset:
    """Prepared country-level feature matrix X, binary label y, and metadata."""

    X: np.ndarray
    y: np.ndarray
    meta: list[tuple[str, str, str, float]]


class ClassificationService:
    """Orchestrates leak-free dataset assembly and classifier evaluation."""

    def __init__(self, repo: AnalysisRepository) -> None:
        self._repo = repo

    @staticmethod
    def list_algorithms() -> tuple[Algorithm, ...]:
        return tuple(ALGORITHMS.values())

    def evaluate(self, request: ClassificationRequest) -> ClassificationEvaluation:
        """Build the malaria-reduction dataset and evaluate the requested classifier."""
        started = time.perf_counter()

        algorithm = get_algorithm(request.algorithm)
        parameters = algorithm.parse(request.parameters)
        self._validate_request_settings(request, algorithm)

        feature_codes = (
            tuple(dict.fromkeys(request.feature_codes))
            if request.feature_codes
            else DEFAULT_FEATURES
        )
        if TARGET_INDICATOR in feature_codes:
            raise InvalidQueryError(
                f"Target indicator '{TARGET_INDICATOR}' cannot be used as an input feature."
            )
        for code in (TARGET_INDICATOR, *feature_codes):
            if self._repo.find_indicator(code) is None:
                raise UnknownIndicatorError(f"Unknown indicator '{code}'.")

        dataset = self._build_dataset(feature_codes, request.threshold)
        eval_indices, y_pred, best_params = self._run_validation(
            algorithm, parameters, dataset, request
        )

        y_true_eval = dataset.y[eval_indices]
        metrics = binary_metrics(y_true_eval, y_pred)
        predictions = tuple(
            CountryPrediction(
                country_iso3=dataset.meta[idx][0],
                country_name=dataset.meta[idx][1],
                subregion=dataset.meta[idx][2],
                actual=int(dataset.y[idx]),
                predicted=int(pred),
                reduction=float(dataset.meta[idx][3]),
            )
            for idx, pred in zip(eval_indices, y_pred, strict=True)
        )

        elapsed_ms = int(round((time.perf_counter() - started) * 1000))
        return ClassificationEvaluation(
            algorithm=algorithm.key,
            algorithm_label=algorithm.label,
            validation=request.validation,
            threshold=request.threshold,
            feature_codes=feature_codes,
            n_total=int(len(dataset.y)),
            n_positive=int(dataset.y.sum()),
            n_evaluated=int(len(eval_indices)),
            elapsed_ms=elapsed_ms,
            parameters=parameters,
            best_parameters=best_params,
            metrics=metrics,
            predictions=predictions,
        )

    def _validate_request_settings(
        self, request: ClassificationRequest, algorithm: Algorithm
    ) -> None:
        if request.imputer_strategy not in ALLOWED_IMPUTERS:
            raise InvalidQueryError(
                f"imputer_strategy must be one of: {', '.join(sorted(ALLOWED_IMPUTERS))}."
            )
        if request.validation not in ALLOWED_VALIDATIONS:
            raise InvalidQueryError(
                f"validation must be one of: {', '.join(sorted(ALLOWED_VALIDATIONS))}."
            )
        if request.scoring not in ALLOWED_SCORINGS:
            raise InvalidQueryError(
                f"scoring must be one of: {', '.join(sorted(ALLOWED_SCORINGS))}."
            )
        if not (0.1 <= request.test_size <= 0.5):
            raise InvalidQueryError("test_size must be between 0.1 and 0.5.")
        if not (2 <= request.inner_folds <= 10):
            raise InvalidQueryError("inner_folds must be between 2 and 10.")
        if request.validation == "nested" and algorithm.tuned_parameter is None:
            raise InvalidQueryError(
                f"Algorithm '{algorithm.key}' has no tunable hyperparameter for nested CV."
            )

    def _build_dataset(
        self, feature_codes: tuple[str, ...], threshold: float
    ) -> _Dataset:
        """Build 1-row-per-country dataset with features strictly from START_PERIOD (2000-2004)."""
        start_rows = self._repo.country_means(
            (TARGET_INDICATOR, *feature_codes),
            START_PERIOD[0],
            START_PERIOD[1],
            sex=Sex.BOTH,
            group_by="subregion",
        )
        end_rows = self._repo.country_means(
            (TARGET_INDICATOR,),
            END_PERIOD[0],
            END_PERIOD[1],
            sex=Sex.BOTH,
            group_by="subregion",
        )
        start_wide = analysis_table(start_rows)
        end_wide = analysis_table(end_rows)

        if (
            start_wide.empty
            or end_wide.empty
            or TARGET_INDICATOR not in start_wide.columns
            or TARGET_INDICATOR not in end_wide.columns
        ):
            raise InvalidQueryError(
                "Not enough malaria incidence observations in 2000–2004 and 2015–2019."
            )

        start_inc = start_wide[TARGET_INDICATOR].dropna()
        end_inc = end_wide[TARGET_INDICATOR].dropna()
        shared = start_inc.index.intersection(end_inc.index)
        if len(shared) < MIN_COUNTRIES:
            raise InvalidQueryError(
                f"At least {MIN_COUNTRIES} countries with both baseline and follow-up malaria incidence are required."
            )

        reduction = (start_inc.loc[shared] - end_inc.loc[shared]).astype(float)
        y = (reduction >= threshold).astype(int).to_numpy()
        if len(np.unique(y)) < 2:
            raise InvalidQueryError(
                f"Threshold {threshold} puts every country into the same class; adjust the threshold so both classes are present."
            )

        feature_frame = pd.DataFrame(index=shared)
        for code in feature_codes:
            if code in start_wide.columns:
                col = start_wide.loc[shared, code].astype(float)
            else:
                col = pd.Series(np.nan, index=shared, dtype=float)
            if code in LOG10_INDICATORS:
                col = apply_log10(col)
            if col.isna().all():
                raise InvalidQueryError(
                    f"Feature indicator '{code}' has no observations in {START_PERIOD[0]}–{START_PERIOD[1]}."
                )
            feature_frame[code] = col

        meta = [
            (iso3, name, subregion, float(reduction.loc[(iso3, name, subregion)]))
            for iso3, name, subregion in shared
        ]
        return _Dataset(X=feature_frame.to_numpy(dtype=float), y=y, meta=meta)

    def _run_validation(
        self,
        algorithm: Algorithm,
        parameters: dict[str, ParamValue],
        dataset: _Dataset,
        request: ClassificationRequest,
    ) -> tuple[np.ndarray, np.ndarray, dict[str, ParamValue] | None]:
        if request.validation == "holdout":
            return self._holdout(algorithm, parameters, dataset, request)
        if request.validation == "loo":
            return self._leave_one_out(algorithm, parameters, dataset, request)
        return self._nested(algorithm, parameters, dataset, request)

    def _holdout(
        self,
        algorithm: Algorithm,
        parameters: dict[str, ParamValue],
        dataset: _Dataset,
        request: ClassificationRequest,
    ) -> tuple[np.ndarray, np.ndarray, None]:
        indices = np.arange(len(dataset.y))
        stratify_arg = dataset.y if request.stratify else None
        try:
            train_idx, test_idx = train_test_split(
                indices,
                test_size=request.test_size,
                random_state=request.random_state,
                stratify=stratify_arg,
            )
        except ValueError as exc:
            raise InvalidQueryError(
                f"Cannot create hold-out split with current settings: {exc}"
            ) from exc

        self._check_knn_k(algorithm, parameters, len(train_idx))
        pipe = build_pipeline(
            algorithm,
            parameters,
            imputer_strategy=request.imputer_strategy,
            scale=request.scale,
        )
        pipe.fit(dataset.X[train_idx], dataset.y[train_idx])
        y_pred = pipe.predict(dataset.X[test_idx])
        return test_idx, y_pred, None

    def _leave_one_out(
        self,
        algorithm: Algorithm,
        parameters: dict[str, ParamValue],
        dataset: _Dataset,
        request: ClassificationRequest,
    ) -> tuple[np.ndarray, np.ndarray, None]:
        self._check_knn_k(algorithm, parameters, len(dataset.y) - 1)
        pipe = build_pipeline(
            algorithm,
            parameters,
            imputer_strategy=request.imputer_strategy,
            scale=request.scale,
        )
        y_pred = cross_val_predict(pipe, dataset.X, dataset.y, cv=LeaveOneOut())
        return np.arange(len(dataset.y)), y_pred, None

    def _nested(
        self,
        algorithm: Algorithm,
        parameters: dict[str, ParamValue],
        dataset: _Dataset,
        request: ClassificationRequest,
    ) -> tuple[np.ndarray, np.ndarray, dict[str, ParamValue]]:
        assert algorithm.tuned_parameter is not None
        tuned_spec = next(
            s for s in algorithm.parameters if s.name == algorithm.tuned_parameter
        )
        raw_grid = request.tuning_values or algorithm.default_tuning_values
        if not raw_grid:
            raise InvalidQueryError("Provide at least one tuning value for nested CV.")
        grid_values = [tuned_spec.parse(v) for v in raw_grid]

        # Outer LOO removes 1 sample, so the minority class in an outer fold can drop by 1.
        _, class_counts = np.unique(dataset.y, return_counts=True)
        max_safe_folds = int(class_counts.min()) - 1
        if max_safe_folds < request.inner_folds:
            raise InvalidQueryError(
                f"inner_folds={request.inner_folds} exceeds the minority class size available inside outer LOO folds ({max_safe_folds})."
            )

        # Ensure KNN k values fit inside the smallest inner training fold.
        outer_train_size = len(dataset.y) - 1
        min_inner_train = outer_train_size - int(
            np.ceil(outer_train_size / request.inner_folds)
        )
        if algorithm.key == "knn" and algorithm.tuned_parameter == "n_neighbors":
            if any(int(v) > min_inner_train for v in grid_values):
                raise InvalidQueryError(
                    f"KNN tuning values must be <= {min_inner_train} (smallest inner CV training fold)."
                )

        pipe = build_pipeline(
            algorithm,
            parameters,
            imputer_strategy=request.imputer_strategy,
            scale=request.scale,
        )
        inner_cv = StratifiedKFold(
            n_splits=request.inner_folds,
            shuffle=True,
            random_state=request.random_state,
        )
        search = GridSearchCV(
            estimator=pipe,
            param_grid={f"model__{algorithm.tuned_parameter}": grid_values},
            cv=inner_cv,
            scoring=request.scoring,
            refit=True,
        )
        y_pred = cross_val_predict(search, dataset.X, dataset.y, cv=LeaveOneOut())

        # Fit once on the full dataset to report the single best hyperparameter value.
        search.fit(dataset.X, dataset.y)
        best_val = search.best_params_[f"model__{algorithm.tuned_parameter}"]
        best_params = {**parameters, algorithm.tuned_parameter: best_val}
        return np.arange(len(dataset.y)), y_pred, best_params

    def _check_knn_k(
        self,
        algorithm: Algorithm,
        parameters: dict[str, ParamValue],
        train_size: int,
    ) -> None:
        if algorithm.key == "knn" and int(parameters["n_neighbors"]) > train_size:
            raise InvalidQueryError(
                f"n_neighbors ({parameters['n_neighbors']}) cannot exceed training fold size ({train_size})."
            )

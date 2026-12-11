"""Algorithm registry, parameter validation, and leak-free scikit-learn pipeline builder."""

from __future__ import annotations

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any, Literal

from sklearn.dummy import DummyClassifier
from sklearn.impute import SimpleImputer
from sklearn.neighbors import KNeighborsClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC

from app.errors import InvalidQueryError, UnknownAlgorithmError

ParamValue = int | float | str


@dataclass(frozen=True)
class ParameterSpec:
    """Metadata and validation rule for one classifier hyperparameter."""

    name: str
    label: str
    kind: Literal["int", "float", "choice"]
    default: ParamValue
    minimum: float | None = None
    maximum: float | None = None
    choices: tuple[str, ...] = ()

    def parse(self, raw: Any) -> ParamValue:
        """Validate and coerce one raw hyperparameter value, raising InvalidQueryError."""
        if self.kind == "int":
            if isinstance(raw, bool):
                raise InvalidQueryError(f"Parameter '{self.name}' must be an integer.")
            try:
                if isinstance(raw, float) and not raw.is_integer():
                    raise ValueError
                val = int(raw)
            except (TypeError, ValueError) as exc:
                raise InvalidQueryError(
                    f"Parameter '{self.name}' must be an integer."
                ) from exc
            if self.minimum is not None and val < self.minimum:
                raise InvalidQueryError(
                    f"Parameter '{self.name}' must be >= {int(self.minimum)}."
                )
            if self.maximum is not None and val > self.maximum:
                raise InvalidQueryError(
                    f"Parameter '{self.name}' must be <= {int(self.maximum)}."
                )
            return val

        if self.kind == "float":
            if isinstance(raw, bool):
                raise InvalidQueryError(f"Parameter '{self.name}' must be a number.")
            try:
                val_f = float(raw)
            except (TypeError, ValueError) as exc:
                raise InvalidQueryError(
                    f"Parameter '{self.name}' must be a number."
                ) from exc
            if self.minimum is not None and val_f < self.minimum:
                raise InvalidQueryError(
                    f"Parameter '{self.name}' must be >= {self.minimum}."
                )
            if self.maximum is not None and val_f > self.maximum:
                raise InvalidQueryError(
                    f"Parameter '{self.name}' must be <= {self.maximum}."
                )
            return val_f

        text = str(raw)
        if text not in self.choices:
            allowed = ", ".join(self.choices)
            raise InvalidQueryError(
                f"Parameter '{self.name}' must be one of: {allowed}."
            )
        return text


@dataclass(frozen=True)
class Algorithm:
    """Registered classification algorithm with parameter metadata and factory."""

    key: str
    label: str
    description: str
    factory: Callable[..., Any]
    parameters: tuple[ParameterSpec, ...] = ()
    tuned_parameter: str | None = None
    default_tuning_values: tuple[int | float, ...] = ()

    def parse(self, raw_params: Mapping[str, Any] | None) -> dict[str, ParamValue]:
        """Validate supplied parameters, reject unknown names, and apply defaults."""
        incoming = dict(raw_params or {})
        specs = {spec.name: spec for spec in self.parameters}
        unknown = sorted(set(incoming) - set(specs))
        if unknown:
            raise InvalidQueryError(
                f"Unknown parameter(s) for {self.key}: {', '.join(unknown)}."
            )
        parsed: dict[str, ParamValue] = {}
        for spec in self.parameters:
            parsed[spec.name] = (
                spec.parse(incoming[spec.name])
                if spec.name in incoming
                else spec.default
            )
        return parsed

    def make(self, **params: ParamValue) -> Any:
        return self.factory(**params)


ALGORITHMS: dict[str, Algorithm] = {
    "dummy": Algorithm(
        key="dummy",
        label="Baseline (Majority Class)",
        description="Predicts the most frequent class in the training fold; benchmark every real model must beat.",
        factory=lambda: DummyClassifier(strategy="most_frequent"),
    ),
    "knn": Algorithm(
        key="knn",
        label="k-Nearest Neighbors (KNN)",
        description="Classifies each country by the majority vote of its k closest neighbors in feature space.",
        factory=KNeighborsClassifier,
        parameters=(
            ParameterSpec(
                name="n_neighbors",
                label="Neighbors (k)",
                kind="int",
                default=5,
                minimum=1,
                maximum=25,
            ),
            ParameterSpec(
                name="weights",
                label="Vote weighting",
                kind="choice",
                default="uniform",
                choices=("uniform", "distance"),
            ),
            ParameterSpec(
                name="metric",
                label="Distance metric",
                kind="choice",
                default="euclidean",
                choices=("euclidean", "manhattan"),
            ),
        ),
        tuned_parameter="n_neighbors",
        default_tuning_values=(1, 3, 5, 7, 9, 11),
    ),
    "svm": Algorithm(
        key="svm",
        label="Support Vector Machine (SVM)",
        description="Finds a maximum-margin boundary separating high-reduction from low-reduction countries.",
        factory=SVC,
        parameters=(
            ParameterSpec(
                name="C",
                label="Regularization (C)",
                kind="float",
                default=1.0,
                minimum=0.001,
                maximum=1000.0,
            ),
            ParameterSpec(
                name="kernel",
                label="Kernel",
                kind="choice",
                default="rbf",
                choices=("rbf", "linear"),
            ),
            ParameterSpec(
                name="gamma",
                label="RBF gamma",
                kind="choice",
                default="scale",
                choices=("scale", "auto"),
            ),
        ),
        tuned_parameter="C",
        default_tuning_values=(0.01, 0.1, 1.0, 10.0, 100.0),
    ),
}


def get_algorithm(key: str) -> Algorithm:
    """Look up a registered algorithm by key or raise UnknownAlgorithmError."""
    algo = ALGORITHMS.get(key)
    if algo is None:
        available = ", ".join(ALGORITHMS)
        raise UnknownAlgorithmError(
            f"Unknown algorithm '{key}'. Available: {available}."
        )
    return algo


def build_pipeline(
    algorithm: Algorithm,
    parameters: Mapping[str, ParamValue],
    *,
    imputer_strategy: str = "median",
    scale: bool = True,
) -> Pipeline:
    """Assemble a scikit-learn Pipeline so imputation and scaling fit inside training folds only."""
    steps: list[tuple[str, Any]] = [
        ("imputer", SimpleImputer(strategy=imputer_strategy)),
    ]
    if scale:
        steps.append(("scaler", StandardScaler()))
    steps.append(("model", algorithm.make(**parameters)))
    return Pipeline(steps)

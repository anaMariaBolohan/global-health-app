"""Pydantic Data Transfer Objects (DTOs) defining the public JSON REST API contract.

DTOs isolate external clients from internal ORM models and domain dataclasses,
control numeric representation (Decimal -> JSON float), and expose only fields
needed by API consumers.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any, Literal

from pydantic import BaseModel, Field

from app.domain import (
    BinaryMetrics,
    ClassificationEvaluation,
    ClassificationRequest,
    CountryInfo,
    CountryPrediction,
    CountrySeries,
    CountryTrend,
    GroupComparison,
    GroupStats,
    IndicatorInfo,
    Period,
    PeriodAverageReport,
    RelationshipResult,
    SlopeEstimate,
    StatisticalTest,
    TrendsResult,
)
from app.ml.algorithms import Algorithm, ParameterSpec
from app.services.classification_service import DEFAULT_FEATURES


def _to_number(value: Decimal | None) -> float | None:
    """Convert Python Decimal to a JSON number so browser charts can plot it directly."""
    return float(value) if value is not None else None


class CountryResponse(BaseModel):
    iso3: str
    name: str
    subregion: str | None = None

    @classmethod
    def from_domain(cls, country: CountryInfo) -> CountryResponse:
        return cls(iso3=country.iso3, name=country.name, subregion=country.subregion)


class IndicatorResponse(BaseModel):
    code: str
    name: str
    category: str | None = None

    @classmethod
    def from_domain(cls, info: IndicatorInfo) -> IndicatorResponse:
        return cls(code=info.code, name=info.name, category=info.category)


class IndicatorDetailResponse(BaseModel):
    code: str
    name: str
    unit: str | None
    category: str | None = None
    description: str | None = None

    @classmethod
    def from_domain(cls, info: IndicatorInfo) -> IndicatorDetailResponse:
        return cls(
            code=info.code,
            name=info.name,
            unit=info.unit,
            category=info.category,
            description=info.description,
        )


class PeriodResponse(BaseModel):
    start: int
    end: int
    label: str

    @classmethod
    def from_domain(cls, period: Period) -> PeriodResponse:
        return cls(start=period.start, end=period.end, label=period.label)


class CountrySeriesResponse(BaseModel):
    country_iso3: str
    country_name: str
    averages: list[float | None]

    @classmethod
    def from_domain(cls, series: CountrySeries) -> CountrySeriesResponse:
        return cls(
            country_iso3=series.country_iso3,
            country_name=series.country_name,
            averages=[_to_number(val) for val in series.averages],
        )


class PeriodAveragesResponse(BaseModel):
    indicator: IndicatorDetailResponse
    periods: list[PeriodResponse]
    series: list[CountrySeriesResponse]

    @classmethod
    def from_domain(cls, report: PeriodAverageReport) -> PeriodAveragesResponse:
        return cls(
            indicator=IndicatorDetailResponse.from_domain(report.indicator),
            periods=[PeriodResponse.from_domain(p) for p in report.periods],
            series=[CountrySeriesResponse.from_domain(s) for s in report.series],
        )


# ---------------------------------------------------------------------------
# Lab 5 — Statistical analysis response DTOs
# ---------------------------------------------------------------------------


class StatisticalTestResponse(BaseModel):
    name: str
    statistic: float
    p_value: float

    @classmethod
    def from_domain(cls, test: StatisticalTest) -> StatisticalTestResponse:
        return cls(name=test.name, statistic=test.statistic, p_value=test.p_value)


class GroupStatsResponse(BaseModel):
    group: str
    n: int
    mean: float
    median: float

    @classmethod
    def from_domain(cls, stats: GroupStats) -> GroupStatsResponse:
        return cls(group=stats.group, n=stats.n, mean=stats.mean, median=stats.median)


class GroupComparisonResponse(BaseModel):
    indicator: IndicatorDetailResponse
    first_year: int
    last_year: int
    group_by: str
    groups: list[GroupStatsResponse]
    test: StatisticalTestResponse
    figure: dict[str, Any]

    @classmethod
    def from_domain(
        cls,
        comparison: GroupComparison,
        figure: dict[str, Any],
    ) -> GroupComparisonResponse:
        return cls(
            indicator=IndicatorDetailResponse.from_domain(comparison.indicator),
            first_year=comparison.first_year,
            last_year=comparison.last_year,
            group_by=comparison.group_by,
            groups=[GroupStatsResponse.from_domain(g) for g in comparison.groups],
            test=StatisticalTestResponse.from_domain(comparison.test),
            figure=figure,
        )


class SlopeEstimateResponse(BaseModel):
    value: float
    ci_low: float
    ci_high: float

    @classmethod
    def from_domain(cls, slope: SlopeEstimate) -> SlopeEstimateResponse:
        return cls(value=slope.value, ci_low=slope.ci_low, ci_high=slope.ci_high)


class CountryTrendResponse(BaseModel):
    country_iso3: str
    country_name: str
    n: int
    slope: SlopeEstimateResponse
    intercept: float

    @classmethod
    def from_domain(cls, trend: CountryTrend) -> CountryTrendResponse:
        return cls(
            country_iso3=trend.country_iso3,
            country_name=trend.country_name,
            n=trend.n,
            slope=SlopeEstimateResponse.from_domain(trend.slope),
            intercept=trend.intercept,
        )


class TrendsResponse(BaseModel):
    indicator: IndicatorDetailResponse
    first_year: int
    last_year: int
    trends: list[CountryTrendResponse]
    skipped: list[str]
    figure: dict[str, Any]

    @classmethod
    def from_domain(
        cls,
        result: TrendsResult,
        figure: dict[str, Any],
    ) -> TrendsResponse:
        return cls(
            indicator=IndicatorDetailResponse.from_domain(result.indicator),
            first_year=result.first_year,
            last_year=result.last_year,
            trends=[CountryTrendResponse.from_domain(t) for t in result.trends],
            skipped=list(result.skipped),
            figure=figure,
        )


class RelationshipResponse(BaseModel):
    x_indicator: IndicatorDetailResponse
    y_indicator: IndicatorDetailResponse
    control_indicator: IndicatorDetailResponse | None
    x_is_log10: bool
    control_is_log10: bool
    first_year: int
    last_year: int
    n: int
    pearson_r: float
    pearson_p: float
    spearman_rho: float
    spearman_p: float
    slope: SlopeEstimateResponse
    controlled_slope: SlopeEstimateResponse | None
    figure: dict[str, Any]

    @classmethod
    def from_domain(
        cls,
        result: RelationshipResult,
        figure: dict[str, Any],
    ) -> RelationshipResponse:
        return cls(
            x_indicator=IndicatorDetailResponse.from_domain(result.x_indicator),
            y_indicator=IndicatorDetailResponse.from_domain(result.y_indicator),
            control_indicator=(
                IndicatorDetailResponse.from_domain(result.control_indicator)
                if result.control_indicator is not None
                else None
            ),
            x_is_log10=result.x_is_log10,
            control_is_log10=result.control_is_log10,
            first_year=result.first_year,
            last_year=result.last_year,
            n=result.n,
            pearson_r=result.pearson_r,
            pearson_p=result.pearson_p,
            spearman_rho=result.spearman_rho,
            spearman_p=result.spearman_p,
            slope=SlopeEstimateResponse.from_domain(result.slope),
            controlled_slope=(
                SlopeEstimateResponse.from_domain(result.controlled_slope)
                if result.controlled_slope is not None
                else None
            ),
            figure=figure,
        )


# ---------------------------------------------------------------------------
# Lab 5 — Machine learning classification DTOs
# ---------------------------------------------------------------------------


class ParameterSpecResponse(BaseModel):
    name: str
    label: str
    kind: Literal["int", "float", "choice"]
    default: int | float | str
    minimum: float | None = None
    maximum: float | None = None
    choices: list[str] = Field(default_factory=list)

    @classmethod
    def from_spec(cls, spec: ParameterSpec) -> ParameterSpecResponse:
        return cls(
            name=spec.name,
            label=spec.label,
            kind=spec.kind,
            default=spec.default,
            minimum=spec.minimum,
            maximum=spec.maximum,
            choices=list(spec.choices),
        )


class AlgorithmResponse(BaseModel):
    key: str
    label: str
    description: str
    parameters: list[ParameterSpecResponse]
    tuned_parameter: str | None = None
    default_tuning_values: list[int | float] = Field(default_factory=list)

    @classmethod
    def from_algorithm(cls, algo: Algorithm) -> AlgorithmResponse:
        return cls(
            key=algo.key,
            label=algo.label,
            description=algo.description,
            parameters=[ParameterSpecResponse.from_spec(p) for p in algo.parameters],
            tuned_parameter=algo.tuned_parameter,
            default_tuning_values=list(algo.default_tuning_values),
        )


class ClassificationRequestBody(BaseModel):
    algorithm: str
    parameters: dict[str, int | float | str] = Field(default_factory=dict)
    feature_codes: list[str] = Field(default_factory=lambda: list(DEFAULT_FEATURES))
    threshold: float = Field(default=50.0, ge=-500.0, le=1000.0)
    imputer_strategy: Literal["median", "mean"] = "median"
    scale: bool = True
    validation: Literal["holdout", "loo", "nested"] = "holdout"
    test_size: float = Field(default=0.25, ge=0.1, le=0.5)
    random_state: int = Field(default=42, ge=0, le=100_000)
    stratify: bool = True
    tuning_values: list[int | float] | None = None
    inner_folds: int = Field(default=3, ge=2, le=10)
    scoring: Literal["accuracy", "recall", "balanced_accuracy"] = "balanced_accuracy"

    def to_domain(self) -> ClassificationRequest:
        return ClassificationRequest(
            algorithm=self.algorithm.strip().lower(),
            parameters=dict(self.parameters),
            feature_codes=tuple(c.strip() for c in self.feature_codes if c.strip()),
            threshold=self.threshold,
            imputer_strategy=self.imputer_strategy,
            scale=self.scale,
            validation=self.validation,
            test_size=self.test_size,
            random_state=self.random_state,
            stratify=self.stratify,
            tuning_values=(
                tuple(self.tuning_values) if self.tuning_values is not None else None
            ),
            inner_folds=self.inner_folds,
            scoring=self.scoring,
        )


class BinaryMetricsResponse(BaseModel):
    tp: int
    tn: int
    fp: int
    fn: int
    sensitivity: float | None
    specificity: float | None
    precision: float | None
    npv: float | None
    accuracy: float | None

    @classmethod
    def from_domain(cls, metrics: BinaryMetrics) -> BinaryMetricsResponse:
        return cls(
            tp=metrics.tp,
            tn=metrics.tn,
            fp=metrics.fp,
            fn=metrics.fn,
            sensitivity=metrics.sensitivity,
            specificity=metrics.specificity,
            precision=metrics.precision,
            npv=metrics.npv,
            accuracy=metrics.accuracy,
        )


class CountryPredictionResponse(BaseModel):
    country_iso3: str
    country_name: str
    subregion: str
    actual: int
    predicted: int
    reduction: float

    @classmethod
    def from_domain(cls, pred: CountryPrediction) -> CountryPredictionResponse:
        return cls(
            country_iso3=pred.country_iso3,
            country_name=pred.country_name,
            subregion=pred.subregion,
            actual=pred.actual,
            predicted=pred.predicted,
            reduction=pred.reduction,
        )


class ClassificationEvaluationResponse(BaseModel):
    algorithm: str
    algorithm_label: str
    validation: str
    threshold: float
    feature_codes: list[str]
    n_total: int
    n_positive: int
    n_evaluated: int
    elapsed_ms: int
    parameters: dict[str, int | float | str]
    best_parameters: dict[str, int | float | str] | None
    metrics: BinaryMetricsResponse
    predictions: list[CountryPredictionResponse]

    @classmethod
    def from_domain(
        cls, evaluation: ClassificationEvaluation
    ) -> ClassificationEvaluationResponse:
        return cls(
            algorithm=evaluation.algorithm,
            algorithm_label=evaluation.algorithm_label,
            validation=evaluation.validation,
            threshold=evaluation.threshold,
            feature_codes=list(evaluation.feature_codes),
            n_total=evaluation.n_total,
            n_positive=evaluation.n_positive,
            n_evaluated=evaluation.n_evaluated,
            elapsed_ms=evaluation.elapsed_ms,
            parameters=dict(evaluation.parameters),
            best_parameters=(
                dict(evaluation.best_parameters)
                if evaluation.best_parameters is not None
                else None
            ),
            metrics=BinaryMetricsResponse.from_domain(evaluation.metrics),
            predictions=[
                CountryPredictionResponse.from_domain(p) for p in evaluation.predictions
            ],
        )

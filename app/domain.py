"""Plain, immutable domain data classes shared across application layers.

These types keep SQLAlchemy ORM rows out of services and templates, and keep
HTTP request objects out of services and repositories.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from decimal import Decimal
from enum import StrEnum

from app.models import Sex


class ObservationSort(StrEnum):
    """Supported deterministic sort orders for browsing observations."""

    COUNTRY_ASC = "country_asc"
    COUNTRY_DESC = "country_desc"
    YEAR_DESC = "year_desc"
    YEAR_ASC = "year_asc"
    VALUE_DESC = "value_desc"
    VALUE_ASC = "value_asc"
    INDICATOR_ASC = "indicator_asc"
    OUTLIERS_FIRST = "outliers_first"


@dataclass(frozen=True)
class ObservationCriteria:
    """Filters and sort order for observations; ``None`` means 'do not filter on this'."""

    country_iso3: str | None = None
    indicator_code: str | None = None
    region: str | None = None
    sex: Sex | None = None
    year_from: int | None = None
    year_to: int | None = None
    sort: ObservationSort = ObservationSort.COUNTRY_ASC


@dataclass(frozen=True)
class ObservationListItem:
    """One observation joined with its country and indicator metadata, ready to display."""

    country_name: str
    country_iso3: str
    region: str | None
    subregion: str | None
    indicator_code: str
    indicator_name: str
    unit: str | None
    year: int
    sex: Sex
    value: Decimal | None
    value_low: Decimal | None = None
    value_high: Decimal | None = None
    is_outlier: bool = False


@dataclass(frozen=True)
class Option:
    """One choice inside an HTML select drop-down."""

    value: str
    label: str


@dataclass(frozen=True)
class FilterOptions:
    """All drop-down lists rendered in the observation filter form."""

    countries: list[Option]
    indicators: list[Option]
    regions: list[Option]
    sexes: list[Option]
    sort_options: list[Option] = field(default_factory=list)


@dataclass(frozen=True)
class CountryInfo:
    """Reference metadata for one Sub-Saharan African country."""

    iso3: str
    name: str
    region: str | None = None
    subregion: str | None = None


@dataclass(frozen=True)
class IndicatorInfo:
    """Detailed metadata for one indicator stored in the catalog."""

    code: str
    name: str
    unit: str | None
    category: str | None = None
    description: str | None = None


@dataclass(frozen=True)
class Period:
    """Inclusive year bucket used for multi-year average comparisons."""

    start: int
    end: int

    @property
    def label(self) -> str:
        return str(self.start) if self.start == self.end else f"{self.start}–{self.end}"


@dataclass(frozen=True)
class PeriodAverageQuery:
    """Parameters for computing per-country averages over fixed year buckets."""

    indicator_code: str
    country_iso3s: tuple[str, ...]
    first_year: int = 2000
    last_year: int = 2024
    period_years: int = 5
    sex: Sex = Sex.BOTH


@dataclass(frozen=True)
class PeriodAverage:
    """One aggregated row returned by PostgreSQL for a country and year bucket."""

    country_iso3: str
    country_name: str
    period_start: int
    average: Decimal
    observation_count: int


@dataclass(frozen=True)
class CountrySeries:
    """One country's aligned sequence of period averages (None where no data exists)."""

    country_iso3: str
    country_name: str
    averages: tuple[Decimal | None, ...]


@dataclass(frozen=True)
class PeriodAverageReport:
    """Complete period-average report assembled by PeriodAverageService."""

    indicator: IndicatorInfo
    periods: tuple[Period, ...]
    series: tuple[CountrySeries, ...]


# ---------------------------------------------------------------------------
# Lab 5 — Statistical analysis & machine learning domain types
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class CountryValue:
    """One country-level mean value for one indicator over a year window."""

    country_iso3: str
    country_name: str
    group: str | None
    indicator_code: str
    value: float


@dataclass(frozen=True)
class YearValue:
    """One yearly observation for trend regression."""

    country_iso3: str
    country_name: str
    year: int
    value: float


@dataclass(frozen=True)
class StatisticalTest:
    """Outcome of a hypothesis test (e.g., Mann-Whitney U or Kruskal-Wallis H)."""

    name: str
    statistic: float
    p_value: float


@dataclass(frozen=True)
class GroupStats:
    """Summary statistics and underlying country points for one comparison group."""

    group: str
    n: int
    mean: float
    median: float
    country_names: tuple[str, ...]
    values: tuple[float, ...]


@dataclass(frozen=True)
class GroupComparisonQuery:
    """Parameters for comparing an indicator across geographic or income groups."""

    indicator_code: str
    groups: tuple[str, ...]
    first_year: int = 2015
    last_year: int = 2019
    group_by: str = "subregion"


@dataclass(frozen=True)
class GroupComparison:
    """Complete group comparison result (summary table + rank-based test)."""

    indicator: IndicatorInfo
    first_year: int
    last_year: int
    group_by: str
    groups: tuple[GroupStats, ...]
    test: StatisticalTest


@dataclass(frozen=True)
class SlopeEstimate:
    """OLS regression slope together with its 95% confidence interval."""

    value: float
    ci_low: float
    ci_high: float


@dataclass(frozen=True)
class CountryTrend:
    """OLS linear trend (value ~ year) for one country."""

    country_iso3: str
    country_name: str
    n: int
    slope: SlopeEstimate
    intercept: float
    points: tuple[YearValue, ...]


@dataclass(frozen=True)
class TrendsQuery:
    """Parameters for fitting per-country OLS trends over a year range."""

    indicator_code: str
    country_iso3s: tuple[str, ...]
    first_year: int = 2000
    last_year: int = 2024


@dataclass(frozen=True)
class TrendsResult:
    """Per-country linear trends plus any countries skipped for insufficient years."""

    indicator: IndicatorInfo
    first_year: int
    last_year: int
    trends: tuple[CountryTrend, ...]
    skipped: tuple[str, ...]


@dataclass(frozen=True)
class RelationshipQuery:
    """Parameters for measuring association between x and y, with an optional confounder."""

    x_code: str
    y_code: str
    first_year: int = 2015
    last_year: int = 2019
    control_code: str | None = None


@dataclass(frozen=True)
class ScatterPoint:
    """One country point on the x-y relationship scatter plot."""

    country_iso3: str
    country_name: str
    group: str
    x: float
    y: float


@dataclass(frozen=True)
class RelationshipResult:
    """Correlations (Pearson r, Spearman rho), OLS slope, and optional controlled slope."""

    x_indicator: IndicatorInfo
    y_indicator: IndicatorInfo
    control_indicator: IndicatorInfo | None
    x_is_log10: bool
    control_is_log10: bool
    first_year: int
    last_year: int
    n: int
    pearson_r: float
    pearson_p: float
    spearman_rho: float
    spearman_p: float
    slope: SlopeEstimate
    intercept: float
    controlled_slope: SlopeEstimate | None
    points: tuple[ScatterPoint, ...]


@dataclass(frozen=True)
class BinaryMetrics:
    """Confusion matrix counts and derived binary classification metrics."""

    tp: int
    tn: int
    fp: int
    fn: int
    sensitivity: float | None
    specificity: float | None
    precision: float | None
    npv: float | None
    accuracy: float | None


@dataclass(frozen=True)
class CountryPrediction:
    """Actual vs. predicted class for one evaluated country."""

    country_iso3: str
    country_name: str
    subregion: str
    actual: int
    predicted: int
    reduction: float


@dataclass(frozen=True)
class ClassificationRequest:
    """Settings for one binary classification experiment on country-level data."""

    algorithm: str
    parameters: dict[str, int | float | str]
    feature_codes: tuple[str, ...]
    threshold: float = 50.0
    imputer_strategy: str = "median"
    scale: bool = True
    validation: str = "holdout"
    test_size: float = 0.25
    random_state: int = 42
    stratify: bool = True
    tuning_values: tuple[int | float, ...] | None = None
    inner_folds: int = 3
    scoring: str = "balanced_accuracy"


@dataclass(frozen=True)
class ClassificationEvaluation:
    """Complete result of one classification evaluation run."""

    algorithm: str
    algorithm_label: str
    validation: str
    threshold: float
    feature_codes: tuple[str, ...]
    n_total: int
    n_positive: int
    n_evaluated: int
    elapsed_ms: int
    parameters: dict[str, int | float | str]
    best_parameters: dict[str, int | float | str] | None
    metrics: BinaryMetrics
    predictions: tuple[CountryPrediction, ...]

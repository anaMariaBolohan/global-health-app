"""Confusion matrix counts and derived binary classification metrics."""

from __future__ import annotations

from collections.abc import Sequence

from sklearn.metrics import confusion_matrix

from app.domain import BinaryMetrics


def _ratio(numerator: int, denominator: int) -> float | None:
    if denominator == 0:
        return None
    return float(numerator / denominator)


def binary_metrics(y_true: Sequence[int], y_pred: Sequence[int]) -> BinaryMetrics:
    """Compute TP/TN/FP/FN and five derived metrics; zero-denominator metrics become None."""
    tn, fp, fn, tp = (
        int(v) for v in confusion_matrix(y_true, y_pred, labels=[0, 1]).ravel()
    )
    total = tp + tn + fp + fn
    return BinaryMetrics(
        tp=tp,
        tn=tn,
        fp=fp,
        fn=fn,
        sensitivity=_ratio(tp, tp + fn),
        specificity=_ratio(tn, tn + fp),
        precision=_ratio(tp, tp + fp),
        npv=_ratio(tn, tn + fn),
        accuracy=_ratio(tp + tn, total),
    )

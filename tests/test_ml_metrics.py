"""Unit tests for binary confusion-matrix metrics."""

from __future__ import annotations

import pytest

from app.ml.metrics import binary_metrics


def test_binary_metrics_computes_all_counts_and_ratios() -> None:
    y_true = [1, 1, 1, 0, 0, 0]
    y_pred = [1, 1, 0, 0, 0, 1]  # TP=2, FN=1, TN=2, FP=1
    m = binary_metrics(y_true, y_pred)

    assert (m.tp, m.tn, m.fp, m.fn) == (2, 2, 1, 1)
    assert m.sensitivity == pytest.approx(2 / 3)
    assert m.specificity == pytest.approx(2 / 3)
    assert m.precision == pytest.approx(2 / 3)
    assert m.npv == pytest.approx(2 / 3)
    assert m.accuracy == pytest.approx(4 / 6)


def test_binary_metrics_handles_zero_positive_predictions_without_div_by_zero() -> None:
    # Majority-class baseline predicting all 0s -> TP=0, FP=0 -> precision is None.
    m = binary_metrics([1, 1, 0, 0, 0], [0, 0, 0, 0, 0])
    assert (m.tp, m.tn, m.fp, m.fn) == (0, 3, 0, 2)
    assert m.sensitivity == 0.0
    assert m.specificity == 1.0
    assert m.precision is None
    assert m.npv == pytest.approx(3 / 5)
    assert m.accuracy == pytest.approx(3 / 5)

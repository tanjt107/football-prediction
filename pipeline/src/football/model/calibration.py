from __future__ import annotations

from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True)
class CalibrationBin:
    bin_low: float
    bin_high: float
    count: int
    predicted_mean: float
    observed_rate: float


@dataclass(frozen=True)
class CalibrationSummary:
    matches_count: int
    log_loss: float
    rps: float
    brier_score: float
    accuracy: float
    bins: list[CalibrationBin]


def evaluate_predictions(probs: np.ndarray, outcomes: np.ndarray, n_bins: int = 10) -> CalibrationSummary:
    n = len(outcomes)
    if n == 0:
        return CalibrationSummary(0, 0.0, 0.0, 0.0, 0.0, [])

    p = np.clip(np.asarray(probs, dtype=np.float64), 1e-7, 1.0 - 1e-7)
    p /= p.sum(axis=1, keepdims=True)
    y = np.asarray(outcomes, dtype=np.int32)
    one_hot = np.eye(3, dtype=np.float64)[y]

    log_loss = float(-np.mean(np.log(p[np.arange(n), y])))
    brier = float(np.mean(np.sum((p - one_hot) ** 2, axis=1)))
    cdf_diff = np.cumsum(p, axis=1)[:, :2] - np.cumsum(one_hot, axis=1)[:, :2]
    rps = float(np.mean(0.5 * np.sum(cdf_diff**2, axis=1)))
    accuracy = float(np.mean(np.argmax(p, axis=1) == y))

    flat_p, flat_y = p.ravel(), one_hot.ravel()
    edges = np.linspace(0.0, 1.0, n_bins + 1)
    bins = [
        CalibrationBin(
            round(float(edges[i]), 2),
            round(float(edges[i + 1]), 2),
            int(mask.sum()),
            round(float(flat_p[mask].mean()), 4),
            round(float(flat_y[mask].mean()), 4),
        )
        for i in range(n_bins)
        if np.any(mask := (flat_p >= edges[i]) & (flat_p <= edges[i + 1] if i == n_bins - 1 else flat_p < edges[i + 1]))
    ]
    return CalibrationSummary(n, round(log_loss, 6), round(rps, 6), round(brier, 6), round(accuracy, 4), bins)

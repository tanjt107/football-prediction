from __future__ import annotations

import numpy as np


def calibrate_targets(
    home_goals: np.ndarray,
    away_goals: np.ndarray,
    home_xg: np.ndarray,
    away_xg: np.ndarray,
    xg_weight: float,
) -> tuple[np.ndarray, np.ndarray]:
    has_xg = np.isfinite(home_xg) & np.isfinite(away_xg) & ((home_xg + away_xg) > 0)
    if xg_weight <= 0.0 or not np.any(has_xg):
        return home_goals, away_goals

    xg_sum = float(home_xg[has_xg].sum() + away_xg[has_xg].sum())
    xg_scale = float(home_goals[has_xg].sum() + away_goals[has_xg].sum()) / xg_sum if xg_sum > 0 else 1.0
    w = float(np.clip(xg_weight, 0.0, 1.0))
    return (
        np.where(has_xg, (1.0 - w) * home_goals + w * home_xg * xg_scale, home_goals),
        np.where(has_xg, (1.0 - w) * away_goals + w * away_xg * xg_scale, away_goals),
    )

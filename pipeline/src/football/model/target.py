from __future__ import annotations

import re
from typing import Sequence

import numpy as np

_MINUTE_RE = re.compile(r"^\s*(1?\d{1,2})")


def _parse_minute(raw: str | int) -> int | None:
    if isinstance(raw, int):
        return raw
    m = _MINUTE_RE.match(str(raw))
    return int(m.group(1)) if m else None


def late_leading_adjusted_goals(
    home_goals: int,
    away_goals: int,
    home_timings: Sequence[str | int] | None,
    away_timings: Sequence[str | int] | None,
    late_goal_discount: float = 0.4,
    from_minute: int = 70,
) -> tuple[float, float]:
    if late_goal_discount <= 0.0 or home_timings is None or away_timings is None:
        return float(home_goals), float(away_goals)

    events: list[tuple[int, int]] = []
    for side, timings in ((0, home_timings), (1, away_timings)):
        for raw in timings:
            minute = _parse_minute(raw)
            if minute is None:
                return float(home_goals), float(away_goals)
            events.append((min(minute, 90), side))

    if len(events) != home_goals + away_goals:
        return float(home_goals), float(away_goals)

    score = [0, 0]
    adj = [0.0, 0.0]
    span = max(90 - from_minute, 1)
    for minute, side in sorted(events):
        score[side] += 1
        decay = max(minute - from_minute, 0) / span * late_goal_discount
        adj[side] += 1.0 - decay if (score[side] - score[1 - side]) > 1 else 1.0
    return adj[0], adj[1]


def calibrate_targets(
    home_goals: np.ndarray,
    away_goals: np.ndarray,
    home_adj: np.ndarray,
    away_adj: np.ndarray,
    home_xg: np.ndarray,
    away_xg: np.ndarray,
    xg_weight: float,
) -> tuple[np.ndarray, np.ndarray]:
    adj_sum = float(home_adj.sum() + away_adj.sum())
    adj_scale = float(home_goals.sum() + away_goals.sum()) / adj_sum if adj_sum > 0 else 1.0
    h_adj, a_adj = home_adj * adj_scale, away_adj * adj_scale

    has_xg = np.isfinite(home_xg) & np.isfinite(away_xg) & ((home_xg + away_xg) > 0)
    if xg_weight <= 0.0 or not np.any(has_xg):
        return h_adj, a_adj

    xg_sum = float(home_xg[has_xg].sum() + away_xg[has_xg].sum())
    xg_scale = float(home_goals[has_xg].sum() + away_goals[has_xg].sum()) / xg_sum if xg_sum > 0 else 1.0
    w = float(np.clip(xg_weight, 0.0, 1.0))
    return (
        np.where(has_xg, (1.0 - w) * h_adj + w * home_xg * xg_scale, h_adj),
        np.where(has_xg, (1.0 - w) * a_adj + w * away_xg * xg_scale, a_adj),
    )

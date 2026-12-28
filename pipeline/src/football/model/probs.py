from __future__ import annotations

import math
from typing import Sequence

import numpy as np

MAX_GOALS = 12
LOG_RATE_MIN = -3.0
LOG_RATE_MAX = 2.5
DEFAULT_BASE_GOALS = 1.37
DEFAULT_RHO = -0.05


def expected_goals(
    avg_goal: float,
    home_adv: float,
    home_offence: float,
    home_defence: float,
    away_offence: float,
    away_defence: float,
    is_neutral: bool = False,
) -> tuple[float, float]:
    ha = 0.0 if is_neutral else home_adv
    home_log = max(LOG_RATE_MIN, min(LOG_RATE_MAX, avg_goal + ha + home_offence + away_defence))
    away_log = max(LOG_RATE_MIN, min(LOG_RATE_MAX, avg_goal - ha + away_offence + home_defence))
    return math.exp(home_log), math.exp(away_log)


def _poisson_pmf(rate: float, max_goals: int = MAX_GOALS) -> np.ndarray:
    rate = max(float(rate), 1e-6)
    probs = np.empty(max_goals + 1, dtype=np.float64)
    p = math.exp(-rate)
    probs[0] = p
    for k in range(1, max_goals):
        p = p * rate / k
        probs[k] = p
    probs[max_goals] = max(0.0, 1.0 - float(probs[:max_goals].sum()))
    return probs


def score_matrix(
    home_exp: float, away_exp: float, rho: float = DEFAULT_RHO, max_goals: int = MAX_GOALS
) -> np.ndarray:
    h, a = max(float(home_exp), 1e-6), max(float(away_exp), 1e-6)
    upper = min(1.0 / (h * a), 1.0) - 1e-6
    lower = max(-1.0 / h, -1.0 / a) + 1e-6
    eff_rho = max(lower, min(upper, float(rho))) if lower < upper else 0.0

    mat = np.outer(_poisson_pmf(h, max_goals), _poisson_pmf(a, max_goals))
    mat[0, 0] *= max(1.0 - h * a * eff_rho, 1e-6)
    mat[0, 1] *= max(1.0 + h * eff_rho, 1e-6)
    mat[1, 0] *= max(1.0 + a * eff_rho, 1e-6)
    mat[1, 1] *= max(1.0 - eff_rho, 1e-6)
    total = float(mat.sum())
    return mat / total if total > 0 else mat


def score_cdf(
    home_exp: float, away_exp: float, rho: float = DEFAULT_RHO, max_goals: int = MAX_GOALS
) -> np.ndarray:
    cdf = np.cumsum(score_matrix(home_exp, away_exp, rho, max_goals).ravel())
    cdf[-1] = 1.0
    return cdf


def match_outcome(home_goals: int, away_goals: int) -> int:
    return 0 if home_goals > away_goals else (2 if home_goals < away_goals else 1)


def match_probs(
    home_exp: float, away_exp: float, handicap: str = "0", rho: float = DEFAULT_RHO
) -> tuple[float, float, float]:
    mat = score_matrix(home_exp, away_exp, rho)
    idx = np.arange(mat.shape[0])
    diff = idx[:, None] - idx[None, :]
    lines = [float(x) for x in str(handicap).strip("[] ").split("/") if x.strip()] or [0.0]

    p_home = p_draw = p_away = 0.0
    for line in lines:
        adj = diff + line
        p_home += float(mat[adj > 1e-9].sum())
        p_away += float(mat[adj < -1e-9].sum())
        p_draw += float(mat[np.abs(adj) <= 1e-9].sum())
    n = len(lines)
    return p_home / n, p_draw / n, p_away / n


def team_rating(
    offence: float, defence: float, base_goals: float = DEFAULT_BASE_GOALS, rho: float = DEFAULT_RHO
) -> tuple[float, float, float]:
    off_goals = base_goals * math.exp(max(LOG_RATE_MIN, min(LOG_RATE_MAX, offence)))
    def_goals = base_goals * math.exp(max(LOG_RATE_MIN, min(LOG_RATE_MAX, defence)))
    p_win, p_draw, _ = match_probs(off_goals, def_goals, "0", rho)
    return off_goals, def_goals, (p_win * 3.0 + p_draw) / 3.0 * 100.0


def kelly_fraction(
    model_prob: float, decimal_odds: float, fraction: float = 0.25, max_stake: float = 0.05
) -> tuple[float, float]:
    if decimal_odds <= 1.0 or not (0.0 < model_prob < 1.0):
        return 0.0, 0.0
    edge = model_prob * decimal_odds - 1.0
    return (edge, min(max_stake, (edge / (decimal_odds - 1.0)) * fraction)) if edge > 0 else (edge, 0.0)


def devig_probs(odds: Sequence[float | None]) -> tuple[list[float | None], float | None]:
    """Convert a complete decimal-odds pool into multiplicative de-vigged fair probs + overround."""
    if len(odds) < 2 or any(o is None or float(o) <= 1.0 for o in odds):
        return [None] * len(odds), None
    inv = [1.0 / float(o) for o in odds]
    total = sum(inv)
    if total < 0.99:
        return [None] * len(odds), None
    return [x / total for x in inv], total - 1.0


def shrink_divergence(
    model_prob: float, market_prob: float | None, cap: float = 0.10, tail_weight: float = 0.20
) -> float:
    """Dampen extreme positive model-vs-market divergences to protect Kelly sizing from unmodeled news."""
    if market_prob is None:
        return model_prob
    div = model_prob - market_prob
    if div <= cap:
        return model_prob
    return min(0.999, market_prob + cap + tail_weight * (div - cap))


def settle_had(home_goals: int, away_goals: int, selection: str, decimal_odds: float) -> float:
    actual = "H" if home_goals > away_goals else ("A" if home_goals < away_goals else "D")
    return (decimal_odds - 1.0) if selection == actual else -1.0


def settle_hdc(
    home_goals: int, away_goals: int, handicap: str, selection: str, decimal_odds: float
) -> float:
    lines = [float(x) for x in str(handicap).strip("[] ").split("/") if x.strip()] or [0.0]
    diff = home_goals - away_goals
    ret = 0.0
    for line in lines:
        adj = diff + line
        if selection == "H":
            ret += decimal_odds if adj > 1e-9 else (1.0 if abs(adj) <= 1e-9 else 0.0)
        else:
            ret += decimal_odds if adj < -1e-9 else (1.0 if abs(adj) <= 1e-9 else 0.0)
    return (ret / len(lines)) - 1.0


def sample_scorelines(
    home_exp: float,
    away_exp: float,
    rho: float,
    size: int,
    rng: np.random.Generator,
    max_goals: int = MAX_GOALS,
) -> tuple[np.ndarray, np.ndarray]:
    picks = np.searchsorted(score_cdf(home_exp, away_exp, rho, max_goals), rng.random(size), side="right")
    cols = max_goals + 1
    return picks // cols, picks % cols

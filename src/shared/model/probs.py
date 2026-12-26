from __future__ import annotations

import math

import numpy as np

DEFAULT_MAX_GOALS = 12
DEFAULT_BASE_GOALS = 1.37
DEFAULT_RHO = -0.05
LOG_RATE_MIN = -3.0
LOG_RATE_MAX = 2.5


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
    home_log = np.clip(avg_goal + ha + home_offence + away_defence, LOG_RATE_MIN, LOG_RATE_MAX)
    away_log = np.clip(avg_goal - ha + away_offence + home_defence, LOG_RATE_MIN, LOG_RATE_MAX)
    return math.exp(float(home_log)), math.exp(float(away_log))


def _poisson_pmf(exp_goals: float, max_goals: int = DEFAULT_MAX_GOALS) -> np.ndarray:
    rate = max(float(exp_goals), 1e-6)
    probs = np.empty(max_goals + 1, dtype=np.float64)
    p = math.exp(-rate)
    probs[0] = p
    for k in range(1, max_goals):
        p = p * rate / k
        probs[k] = p
    probs[max_goals] = max(1.0 - float(probs[:max_goals].sum()), 0.0)
    return probs


def score_matrix(
    home_exp: float,
    away_exp: float,
    rho: float = 0.0,
    max_goals: int = DEFAULT_MAX_GOALS,
) -> np.ndarray:
    matrix = np.outer(
        _poisson_pmf(home_exp, max_goals),
        _poisson_pmf(away_exp, max_goals),
    )

    if rho != 0.0:
        h_rate = max(float(home_exp), 1e-6)
        a_rate = max(float(away_exp), 1e-6)
        upper = min(1.0 / (h_rate * a_rate), 1.0) - 1e-6
        lower = max(-1.0 / h_rate, -1.0 / a_rate) + 1e-6
        eff_rho = float(np.clip(rho, lower, upper)) if lower < upper else 0.0

        matrix[0, 0] *= max(1.0 - h_rate * a_rate * eff_rho, 1e-6)
        matrix[0, 1] *= max(1.0 + h_rate * eff_rho, 1e-6)
        matrix[1, 0] *= max(1.0 + a_rate * eff_rho, 1e-6)
        matrix[1, 1] *= max(1.0 - eff_rho, 1e-6)

    total = float(matrix.sum())
    return matrix / total if total > 0.0 else matrix


def parse_handicap(handicap: str | float | int) -> list[float]:
    if isinstance(handicap, (int, float)):
        return [float(handicap)]
    parts = [float(p.strip()) for p in str(handicap).split("/") if p.strip()]
    return parts or [0.0]


def match_probs(
    home_exp: float,
    away_exp: float,
    handicap: str | float | int = "0",
    rho: float = 0.0,
    max_goals: int = DEFAULT_MAX_GOALS,
) -> tuple[float, float, float]:
    matrix = score_matrix(home_exp, away_exp, rho=rho, max_goals=max_goals)
    goals = np.arange(max_goals + 1)
    diff = goals[:, None] - goals[None, :]

    handicaps = parse_handicap(handicap)
    p_home = p_draw = p_away = 0.0
    for h in handicaps:
        adj = diff + h
        p_home += float(matrix[adj > 1e-9].sum())
        p_away += float(matrix[adj < -1e-9].sum())
        p_draw += float(matrix[np.abs(adj) <= 1e-9].sum())

    n = len(handicaps)
    return p_home / n, p_draw / n, p_away / n


def team_rating_metrics(
    offence: float,
    defence: float,
    base_goals: float = DEFAULT_BASE_GOALS,
    rho: float = DEFAULT_RHO,
) -> dict[str, float]:
    exp_for = base_goals * math.exp(float(np.clip(offence, LOG_RATE_MIN, LOG_RATE_MAX)))
    exp_against = base_goals * math.exp(float(np.clip(defence, LOG_RATE_MIN, LOG_RATE_MAX)))
    p_win, p_draw, _ = match_probs(exp_for, exp_against, handicap="0", rho=rho)
    return {
        "exp_for": exp_for,
        "exp_against": exp_against,
        "rating": (p_win * 3.0 + p_draw) / 3.0 * 100.0,
        "rating_linear": offence - defence,
    }

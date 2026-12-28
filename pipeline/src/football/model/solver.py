from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime
import math
from typing import Iterable, Sequence

import numpy as np
from scipy.optimize import minimize, minimize_scalar

from football.config import ModelParams
from football.model.probs import (
    DEFAULT_BASE_GOALS,
    DEFAULT_RHO,
    LOG_RATE_MAX,
    LOG_RATE_MIN,
    team_rating,
)
from football.model.target import calibrate_targets

PRIOR_LOG_HOME_ADV = 0.12


@dataclass(frozen=True)
class MatchInput:
    match_id: int
    division: str
    home_id: str
    away_id: str
    kickoff_at: datetime
    home_goals: int
    away_goals: int
    home_xg: float | None = None
    away_xg: float | None = None
    is_neutral: bool = False
    is_cross_league: bool = False
    competition_tier: str = "league"


@dataclass(frozen=True)
class TeamInput:
    id: str
    primary_league: str | None = None


@dataclass(frozen=True)
class LeagueRating:
    division: str
    avg_goal: float
    home_adv: float


@dataclass(frozen=True)
class TeamRating:
    id: str
    offence: float
    defence: float
    rating: float
    rating_linear: float
    rank: int | None
    in_team_rating: bool


@dataclass(frozen=True)
class SolverResult:
    leagues: list[LeagueRating]
    teams: list[TeamRating]
    rho: float
    converged: bool


def find_connected_teams(matches: Sequence[MatchInput]) -> set[str]:
    adj: dict[str, set[str]] = {}
    for m in matches:
        adj.setdefault(m.home_id, set()).add(m.away_id)
        adj.setdefault(m.away_id, set()).add(m.home_id)

    visited: set[str] = set()
    largest: set[str] = set()
    for node in adj:
        if node in visited:
            continue
        comp, queue = set(), deque([node])
        visited.add(node)
        while queue:
            cur = queue.popleft()
            comp.add(cur)
            for nxt in adj[cur] - visited:
                visited.add(nxt)
                queue.append(nxt)
        if len(comp) > len(largest):
            largest = comp
    return largest


def compute_match_weights(
    matches: Sequence[MatchInput], as_of: datetime, params: ModelParams
) -> np.ndarray:
    tier_mult = {"cup": params.cup_weight, "friendly": params.friendly_weight}
    weights = np.empty(len(matches), dtype=np.float64)
    for i, m in enumerate(matches):
        age = max((as_of - m.kickoff_at).total_seconds() / 86400.0, 0.0)
        hl = params.cross_league_half_life_days if m.is_cross_league else params.half_life_days
        weights[i] = (2.0 ** (-age / max(hl, 1.0))) * tier_mult.get(m.competition_tier, 1.0)
    return weights


def estimate_rho(
    home_exps: np.ndarray,
    away_exps: np.ndarray,
    actual_home: np.ndarray,
    actual_away: np.ndarray,
    weights: np.ndarray,
    bounds: tuple[float, float] = (-0.20, 0.20),
) -> float:
    mask = (actual_home <= 1) & (actual_away <= 1)
    if int(mask.sum()) < 30:
        return DEFAULT_RHO

    hr, ar = np.maximum(home_exps[mask], 1e-6), np.maximum(away_exps[mask], 1e-6)
    hg, ag, w = actual_home[mask], actual_away[mask], weights[mask]
    m00, m01 = (hg == 0) & (ag == 0), (hg == 0) & (ag == 1)
    m10, m11 = (hg == 1) & (ag == 0), (hg == 1) & (ag == 1)

    # Clamp search interval to the exact feasible domain where all tau > 0
    lo, hi = bounds
    if np.any(m00):
        hi = min(hi, float(np.min(1.0 / (hr[m00] * ar[m00]))) - 1e-5)
    if np.any(m01):
        lo = max(lo, float(np.max(-1.0 / hr[m01])) + 1e-5)
    if np.any(m10):
        lo = max(lo, float(np.max(-1.0 / ar[m10])) + 1e-5)
    if np.any(m11):
        hi = min(hi, 1.0 - 1e-5)
    if lo >= hi:
        return DEFAULT_RHO

    def nll(rho: float) -> float:
        tau = np.ones_like(hr)
        tau[m00] = 1.0 - hr[m00] * ar[m00] * rho
        tau[m01] = 1.0 + hr[m01] * rho
        tau[m10] = 1.0 + ar[m10] * rho
        tau[m11] = 1.0 - rho
        return float(-np.sum(w * np.log(np.maximum(tau, 1e-9))) + 5.0 * rho * rho)

    opt = minimize_scalar(nll, bounds=(lo, hi), method="bounded")
    return float(np.clip(opt.x, lo, hi)) if opt.success else DEFAULT_RHO


def _hierarchical_reg(
    values: np.ndarray,
    group_ids: np.ndarray,
    group_counts: np.ndarray,
    l2_team: float,
    l2_group_prior: float,
) -> tuple[float, np.ndarray]:
    has_group = group_ids >= 0
    grad = np.empty_like(values)
    loss = 0.0

    if np.any(has_group):
        g = group_ids[has_group]
        g_means = np.bincount(g, weights=values[has_group], minlength=len(group_counts)) / np.maximum(group_counts, 1.0)
        diff = values[has_group] - g_means[g]
        loss += 0.5 * (l2_team * float(np.sum(diff * diff)) + l2_group_prior * float(np.sum(group_counts * g_means * g_means)))
        grad[has_group] = l2_team * diff + l2_group_prior * g_means[g]

    if np.any(~has_group):
        v = values[~has_group]
        loss += 0.5 * l2_team * float(np.sum(v * v))
        grad[~has_group] = l2_team * v

    return loss, grad


def fit_dixon_coles(
    matches: Sequence[MatchInput],
    teams: Iterable[TeamInput],
    as_of: datetime,
    params: ModelParams,
    min_team_matches: int = 1,
    min_league_bridges: int = 1,
) -> SolverResult:
    team_list = sorted({t.id: t for t in teams}.values(), key=lambda t: t.id)
    divisions = sorted({m.division for m in matches})
    div_idx = {d: i for i, d in enumerate(divisions)}
    team_idx = {t.id: i for i, t in enumerate(team_list)}
    valid = [m for m in matches if m.home_id in team_idx and m.away_id in team_idx]
    if not valid:
        return SolverResult([], [], DEFAULT_RHO, True)

    n_div, n_teams = len(divisions), len(team_list)
    d_arr = np.array([div_idx[m.division] for m in valid], dtype=np.int32)
    h_arr = np.array([team_idx[m.home_id] for m in valid], dtype=np.int32)
    a_arr = np.array([team_idx[m.away_id] for m in valid], dtype=np.int32)
    ha_flag = np.array([0.0 if m.is_neutral else 1.0 for m in valid], dtype=np.float64)
    w_arr = compute_match_weights(valid, as_of, params)

    hg_raw = np.array([m.home_goals for m in valid], dtype=np.float64)
    ag_raw = np.array([m.away_goals for m in valid], dtype=np.float64)
    h_xg = np.array([np.nan if m.home_xg is None else m.home_xg for m in valid], dtype=np.float64)
    a_xg = np.array([np.nan if m.away_xg is None else m.away_xg for m in valid], dtype=np.float64)
    obs_h, obs_a = calibrate_targets(hg_raw, ag_raw, h_xg, a_xg, params.xg_weight)

    emp_goals = float(np.sum(w_arr * (obs_h + obs_a)) / max(2.0 * float(w_arr.sum()), 1e-9))
    prior_log_goal = math.log(max(emp_goals, 0.3))

    pl_idx = {lg: i for i, lg in enumerate(sorted({t.primary_league for t in team_list if t.primary_league}))}
    group_ids = np.array([pl_idx.get(t.primary_league, -1) for t in team_list], dtype=np.int32)
    group_counts = np.bincount(group_ids[group_ids >= 0], minlength=len(pl_idx)).astype(np.float64)
    l2_group_prior = 0.25 * params.l2_team

    off_offset, def_offset = 2 * n_div, 2 * n_div + n_teams
    x0 = np.zeros(2 * n_div + 2 * n_teams, dtype=np.float64)
    x0[:n_div], x0[n_div:off_offset] = prior_log_goal, PRIOR_LOG_HOME_ADV
    bounds = [(-1.5, 1.5)] * n_div + [(0.0, 0.6)] * n_div + [(-2.5, 2.5)] * (2 * n_teams)

    def log_rates(mu: np.ndarray, ha: np.ndarray, off: np.ndarray, defn: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
        return (
            np.clip(mu[d_arr] + ha[d_arr] * ha_flag + off[h_arr] + defn[a_arr], LOG_RATE_MIN, LOG_RATE_MAX),
            np.clip(mu[d_arr] - ha[d_arr] * ha_flag + off[a_arr] + defn[h_arr], LOG_RATE_MIN, LOG_RATE_MAX),
        )

    def objective(p: np.ndarray) -> tuple[float, np.ndarray]:
        mu, ha, off, defn = p[:n_div], p[n_div:off_offset], p[off_offset:def_offset], p[def_offset:]
        h_log, a_log = log_rates(mu, ha, off, defn)
        h_exp, a_exp = np.exp(h_log), np.exp(a_log)

        nll = float(np.sum(w_arr * (h_exp - obs_h * h_log + a_exp - obs_a * a_log)))
        reg_off, grad_off = _hierarchical_reg(off, group_ids, group_counts, params.l2_team, l2_group_prior)
        reg_def, grad_def = _hierarchical_reg(defn, group_ids, group_counts, params.l2_team, l2_group_prior)
        reg_lg = 0.5 * params.l2_league * float(np.sum((mu - prior_log_goal) ** 2))
        reg_ha = 0.5 * params.l2_home_adv * float(np.sum((ha - PRIOR_LOG_HOME_ADV) ** 2))

        h_res, a_res = w_arr * (h_exp - obs_h), w_arr * (a_exp - obs_a)
        grad = np.empty_like(p)
        grad[:n_div] = np.bincount(d_arr, h_res + a_res, minlength=n_div) + params.l2_league * (mu - prior_log_goal)
        grad[n_div:off_offset] = (
            np.bincount(d_arr, ha_flag * (h_res - a_res), minlength=n_div)
            + params.l2_home_adv * (ha - PRIOR_LOG_HOME_ADV)
        )
        grad[off_offset:def_offset] = (
            np.bincount(h_arr, h_res, minlength=n_teams) + np.bincount(a_arr, a_res, minlength=n_teams) + grad_off
        )
        grad[def_offset:] = (
            np.bincount(a_arr, h_res, minlength=n_teams) + np.bincount(h_arr, a_res, minlength=n_teams) + grad_def
        )
        return nll + reg_off + reg_def + reg_lg + reg_ha, grad

    opt = minimize(objective, x0, method="L-BFGS-B", jac=True, bounds=bounds)
    mu, ha = opt.x[:n_div].copy(), opt.x[n_div:off_offset].copy()
    off, defn = opt.x[off_offset:def_offset].copy(), opt.x[def_offset:].copy()

    connected = find_connected_teams(valid)
    match_cnt: dict[str, int] = {}
    league_bridges: dict[str, int] = {}
    primary_league = {t.id: t.primary_league for t in team_list}
    for m in valid:
        match_cnt[m.home_id] = match_cnt.get(m.home_id, 0) + 1
        match_cnt[m.away_id] = match_cnt.get(m.away_id, 0) + 1
        hl, al = primary_league.get(m.home_id), primary_league.get(m.away_id)
        if hl and al and hl != al:
            league_bridges[hl] = league_bridges.get(hl, 0) + 1
            league_bridges[al] = league_bridges.get(al, 0) + 1
    eligible = {
        t.id for t in team_list
        if t.id in connected
        and match_cnt.get(t.id, 0) >= min_team_matches
        and (min_league_bridges <= 1 or (t.primary_league is not None and league_bridges.get(t.primary_league, 0) >= min_league_bridges))
    } or connected

    anchor = np.array([t.id in eligible for t in team_list], dtype=bool)
    if not np.any(anchor):
        anchor = np.ones(n_teams, dtype=bool)
    off_mean, def_mean = float(off[anchor].mean()), float(defn[anchor].mean())
    off -= off_mean
    defn -= def_mean
    mu += off_mean + def_mean

    if params.rating_scale != 1.0:
        h_before, a_before = log_rates(mu, ha, off, defn)
        exp_before = np.bincount(d_arr, w_arr * (np.exp(h_before) + np.exp(a_before)), minlength=n_div)
        off *= params.rating_scale
        defn *= params.rating_scale
        h_after, a_after = log_rates(mu, ha, off, defn)
        exp_after = np.bincount(d_arr, w_arr * (np.exp(h_after) + np.exp(a_after)), minlength=n_div)
        mu += np.where(exp_after > 0, np.log(np.maximum(exp_before, 1e-12) / np.maximum(exp_after, 1e-12)), 0.0)

    h_log, a_log = log_rates(mu, ha, off, defn)
    rho = estimate_rho(np.exp(h_log), np.exp(a_log), hg_raw.astype(np.int32), ag_raw.astype(np.int32), w_arr)

    rated = sorted((i for i, t in enumerate(team_list) if t.id in eligible), key=lambda i: -(off[i] - defn[i]))
    ranks = {i: r for r, i in enumerate(rated, start=1)}

    return SolverResult(
        leagues=[LeagueRating(d, float(mu[i]), float(ha[i])) for i, d in enumerate(divisions)],
        teams=[
            TeamRating(
                id=t.id,
                offence=float(off[i]),
                defence=float(defn[i]),
                rating=round(team_rating(float(off[i]), float(defn[i]), DEFAULT_BASE_GOALS, rho)[2], 2),
                rating_linear=float(off[i] - defn[i]),
                rank=ranks.get(i),
                in_team_rating=t.id in eligible,
            )
            for i, t in enumerate(team_list)
        ],
        rho=rho,
        converged=bool(opt.success),
    )

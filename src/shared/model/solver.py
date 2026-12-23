from __future__ import annotations

from dataclasses import dataclass
import math
from typing import Iterable, Sequence

import numpy as np
from scipy.optimize import minimize, minimize_scalar

DEFAULT_BASE_GOALS = 1.37
PRIOR_LOG_HOME_ADV = 0.12
DEFAULT_RHO = -0.05
LOG_RATE_MIN = -3.0
LOG_RATE_MAX = 2.5


@dataclass(frozen=True)
class MatchObservation:
    match_id: int
    league: str
    home_id: str
    away_id: str
    adjusted_home_goals: float
    adjusted_away_goals: float
    weight: float
    is_neutral: bool = False
    actual_home_goals: int | None = None
    actual_away_goals: int | None = None


@dataclass(frozen=True)
class TeamSpec:
    id: str
    in_team_rating: bool = True


@dataclass(frozen=True)
class LeagueParams:
    division: str
    avg_goal: float
    home_adv: float
    rho: float = DEFAULT_RHO


@dataclass(frozen=True)
class TeamParams:
    id: str
    offence: float
    defence: float


@dataclass(frozen=True)
class SolverResult:
    leagues: list[LeagueParams]
    teams: list[TeamParams]
    rho: float
    converged: bool = True


def estimate_rho(
    home_exps: np.ndarray,
    away_exps: np.ndarray,
    actual_home_goals: np.ndarray,
    actual_away_goals: np.ndarray,
    match_weights: np.ndarray,
    bounds: tuple[float, float] = (-0.20, 0.20),
) -> float:
    low_score_mask = (actual_home_goals <= 1) & (actual_away_goals <= 1)
    if int(low_score_mask.sum()) < 30:
        return DEFAULT_RHO

    home_rate = np.maximum(home_exps[low_score_mask], 1e-6)
    away_rate = np.maximum(away_exps[low_score_mask], 1e-6)
    hg = actual_home_goals[low_score_mask]
    ag = actual_away_goals[low_score_mask]
    weights = match_weights[low_score_mask]

    score_0_0 = (hg == 0) & (ag == 0)
    score_0_1 = (hg == 0) & (ag == 1)
    score_1_0 = (hg == 1) & (ag == 0)
    score_1_1 = (hg == 1) & (ag == 1)

    def negative_log_likelihood(rho: float) -> float:
        tau = np.ones_like(home_rate)
        tau[score_0_0] = 1.0 - home_rate[score_0_0] * away_rate[score_0_0] * rho
        tau[score_0_1] = 1.0 + home_rate[score_0_1] * rho
        tau[score_1_0] = 1.0 + away_rate[score_1_0] * rho
        tau[score_1_1] = 1.0 - rho
        if np.any(tau <= 1e-6):
            return 1e12
        return float(-np.sum(weights * np.log(tau)) + 5.0 * rho * rho)

    opt = minimize_scalar(negative_log_likelihood, bounds=bounds, method="bounded")
    return float(np.clip(opt.x, bounds[0], bounds[1])) if opt.success else DEFAULT_RHO


def fit_dixon_coles(
    matches: Sequence[MatchObservation],
    teams: Iterable[TeamSpec],
    leagues: Iterable[str],
    l2_team: float = 0.75,
    l2_league_goal: float = 0.5,
    l2_home_adv: float = 1.0,
) -> SolverResult:
    team_list = sorted(teams, key=lambda t: t.id)
    league_list = sorted(set(leagues))
    if not matches or not team_list or not league_list:
        return SolverResult(
            leagues=[
                LeagueParams(lg, math.log(DEFAULT_BASE_GOALS), PRIOR_LOG_HOME_ADV)
                for lg in league_list
            ],
            teams=[TeamParams(t.id, 0.0, 0.0) for t in team_list],
            rho=DEFAULT_RHO,
        )

    league_to_index = {name: i for i, name in enumerate(league_list)}
    team_to_index = {t.id: i for i, t in enumerate(team_list)}
    num_leagues = len(league_list)
    num_teams = len(team_list)

    league_indices = np.array([league_to_index[m.league] for m in matches], dtype=np.int32)
    home_team_indices = np.array([team_to_index[m.home_id] for m in matches], dtype=np.int32)
    away_team_indices = np.array([team_to_index[m.away_id] for m in matches], dtype=np.int32)
    observed_home_goals = np.maximum([m.adjusted_home_goals for m in matches], 0.0)
    observed_away_goals = np.maximum([m.adjusted_away_goals for m in matches], 0.0)
    match_weights = np.maximum([m.weight for m in matches], 0.0)
    has_home_advantage = np.array(
        [0.0 if m.is_neutral else 1.0 for m in matches], dtype=np.float64
    )

    total_weight = max(float(match_weights.sum()), 1e-9)
    empirical_avg_goals = float(
        np.sum(match_weights * (observed_home_goals + observed_away_goals))
        / (2.0 * total_weight)
    )
    prior_log_avg_goal = math.log(max(empirical_avg_goals, 0.3))

    offence_offset = 2 * num_leagues
    defence_offset = offence_offset + num_teams

    initial_params = np.zeros(2 * num_leagues + 2 * num_teams, dtype=np.float64)
    initial_params[:num_leagues] = prior_log_avg_goal
    initial_params[num_leagues:offence_offset] = PRIOR_LOG_HOME_ADV
    bounds = (
        [(-1.5, 1.5)] * num_leagues
        + [(0.0, 0.6)] * num_leagues
        + [(-2.5, 2.5)] * (2 * num_teams)
    )

    def objective_and_grad(params: np.ndarray) -> tuple[float, np.ndarray]:
        league_avg_goals = params[:num_leagues]
        league_home_advs = params[num_leagues:offence_offset]
        team_offences = params[offence_offset:defence_offset]
        team_defences = params[defence_offset:]

        home_log_rate = np.clip(
            league_avg_goals[league_indices]
            + league_home_advs[league_indices] * has_home_advantage
            + team_offences[home_team_indices]
            + team_defences[away_team_indices],
            LOG_RATE_MIN,
            LOG_RATE_MAX,
        )
        away_log_rate = np.clip(
            league_avg_goals[league_indices]
            - league_home_advs[league_indices] * has_home_advantage
            + team_offences[away_team_indices]
            + team_defences[home_team_indices],
            LOG_RATE_MIN,
            LOG_RATE_MAX,
        )
        home_exp = np.exp(home_log_rate)
        away_exp = np.exp(away_log_rate)

        poisson_nll = float(
            np.sum(
                match_weights
                * (
                    home_exp
                    - observed_home_goals * home_log_rate
                    + away_exp
                    - observed_away_goals * away_log_rate
                )
            )
        )
        l2_penalty = (
            0.5 * l2_team * float(np.sum(team_offences**2) + np.sum(team_defences**2))
            + 0.5 * l2_league_goal * float(np.sum((league_avg_goals - prior_log_avg_goal) ** 2))
            + 0.5 * l2_home_adv * float(np.sum((league_home_advs - PRIOR_LOG_HOME_ADV) ** 2))
        )

        home_residual = match_weights * (home_exp - observed_home_goals)
        away_residual = match_weights * (away_exp - observed_away_goals)

        grad = np.empty_like(params)
        grad[:num_leagues] = (
            np.bincount(league_indices, home_residual + away_residual, minlength=num_leagues)
            + l2_league_goal * (league_avg_goals - prior_log_avg_goal)
        )
        grad[num_leagues:offence_offset] = (
            np.bincount(
                league_indices,
                has_home_advantage * (home_residual - away_residual),
                minlength=num_leagues,
            )
            + l2_home_adv * (league_home_advs - PRIOR_LOG_HOME_ADV)
        )
        grad[offence_offset:defence_offset] = (
            np.bincount(home_team_indices, home_residual, minlength=num_teams)
            + np.bincount(away_team_indices, away_residual, minlength=num_teams)
            + l2_team * team_offences
        )
        grad[defence_offset:] = (
            np.bincount(away_team_indices, home_residual, minlength=num_teams)
            + np.bincount(home_team_indices, away_residual, minlength=num_teams)
            + l2_team * team_defences
        )
        return poisson_nll + l2_penalty, grad

    opt = minimize(objective_and_grad, initial_params, method="L-BFGS-B", jac=True, bounds=bounds)
    fitted_avg_goals = opt.x[:num_leagues].copy()
    fitted_home_advs = opt.x[num_leagues:offence_offset].copy()
    fitted_offences = opt.x[offence_offset:defence_offset].copy()
    fitted_defences = opt.x[defence_offset:].copy()

    # Center core rated teams to 0 mean without changing match expected goals
    anchor_mask = np.array([t.in_team_rating for t in team_list], dtype=bool)
    if not np.any(anchor_mask):
        anchor_mask = np.ones(num_teams, dtype=bool)
    offence_mean = float(fitted_offences[anchor_mask].mean())
    defence_mean = float(fitted_defences[anchor_mask].mean())
    fitted_offences -= offence_mean
    fitted_defences -= defence_mean
    fitted_avg_goals += offence_mean + defence_mean

    has_actual_scores = np.array(
        [m.actual_home_goals is not None and m.actual_away_goals is not None for m in matches],
        dtype=bool,
    )
    if np.any(has_actual_scores):
        final_home_log = np.clip(
            fitted_avg_goals[league_indices]
            + fitted_home_advs[league_indices] * has_home_advantage
            + fitted_offences[home_team_indices]
            + fitted_defences[away_team_indices],
            LOG_RATE_MIN,
            LOG_RATE_MAX,
        )
        final_away_log = np.clip(
            fitted_avg_goals[league_indices]
            - fitted_home_advs[league_indices] * has_home_advantage
            + fitted_offences[away_team_indices]
            + fitted_defences[home_team_indices],
            LOG_RATE_MIN,
            LOG_RATE_MAX,
        )
        actual_hg = np.array([m.actual_home_goals or 0 for m in matches], dtype=np.int32)
        actual_ag = np.array([m.actual_away_goals or 0 for m in matches], dtype=np.int32)
        rho_hat = estimate_rho(
            home_exps=np.exp(final_home_log[has_actual_scores]),
            away_exps=np.exp(final_away_log[has_actual_scores]),
            actual_home_goals=actual_hg[has_actual_scores],
            actual_away_goals=actual_ag[has_actual_scores],
            match_weights=match_weights[has_actual_scores],
        )
    else:
        rho_hat = DEFAULT_RHO

    return SolverResult(
        leagues=[
            LeagueParams(
                division=name,
                avg_goal=float(fitted_avg_goals[i]),
                home_adv=float(fitted_home_advs[i]),
                rho=rho_hat,
            )
            for i, name in enumerate(league_list)
        ],
        teams=[
            TeamParams(
                id=team.id,
                offence=float(fitted_offences[i]),
                defence=float(fitted_defences[i]),
            )
            for i, team in enumerate(team_list)
        ],
        rho=rho_hat,
        converged=bool(opt.success),
    )

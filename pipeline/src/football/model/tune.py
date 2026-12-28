from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timedelta
import logging
from typing import Iterator, Sequence

import numpy as np

from football.config import ModelParams
from football.model.calibration import CalibrationSummary, evaluate_predictions
from football.model.probs import expected_goals, match_outcome, match_probs
from football.model.solver import MatchInput, SolverResult, TeamInput, fit_dixon_coles


@dataclass(frozen=True)
class TuneOutcome:
    best_params: ModelParams
    best_metrics: CalibrationSummary
    current_metrics: CalibrationSummary
    should_promote: bool


def iter_walk_forward(
    matches: Sequence[MatchInput],
    teams: Sequence[TeamInput],
    eval_dates: Sequence[datetime],
    params: ModelParams,
    *,
    step_days: int = 30,
    min_train: int = 20,
    min_team_matches: int = 1,
    min_league_bridges: int = 1,
) -> Iterator[tuple[datetime, SolverResult, list[tuple[MatchInput, float, float, tuple[float, float, float]]]]]:
    ordered = sorted(matches, key=lambda m: m.kickoff_at)
    for cutoff in eval_dates:
        horizon = cutoff + timedelta(days=step_days)
        train = [m for m in ordered if m.kickoff_at < cutoff]
        test = [m for m in ordered if cutoff <= m.kickoff_at < horizon]
        if len(train) < min_train or not test:
            continue
        fitted = fit_dixon_coles(train, teams, as_of=cutoff, params=params, min_team_matches=min_team_matches, min_league_bridges=min_league_bridges)
        lg_map, tm_map = {lg.division: lg for lg in fitted.leagues}, {t.id: t for t in fitted.teams}
        scored: list[tuple[MatchInput, float, float, tuple[float, float, float]]] = []
        for m in test:
            if (lg := lg_map.get(m.division)) and (ht := tm_map.get(m.home_id)) and (at := tm_map.get(m.away_id)):
                he, ae = expected_goals(lg.avg_goal, lg.home_adv, ht.offence, ht.defence, at.offence, at.defence, m.is_neutral)
                scored.append((m, he, ae, match_probs(he, ae, "0", fitted.rho)))
        yield cutoff, fitted, scored


def walk_forward_evaluate(
    matches: Sequence[MatchInput],
    teams: Sequence[TeamInput],
    eval_dates: Sequence[datetime],
    params: ModelParams,
    step_days: int = 30,
    min_team_matches: int = 1,
    min_league_bridges: int = 1,
) -> CalibrationSummary:
    probs_list: list[tuple[float, float, float]] = []
    outcomes: list[int] = []
    for _, _, scored in iter_walk_forward(
        matches, teams, eval_dates, params,
        step_days=step_days, min_team_matches=min_team_matches, min_league_bridges=min_league_bridges,
    ):
        for m, _, _, probs in scored:
            probs_list.append(probs)
            outcomes.append(match_outcome(m.home_goals, m.away_goals))
    if not outcomes:
        return CalibrationSummary(0, 999.0, 999.0, 999.0, 0.0, [])
    return evaluate_predictions(np.array(probs_list), np.array(outcomes))


DEFAULT_SEARCH_GRID: dict[str, tuple[float, ...]] = {
    "xg_weight": (0.0, 0.2, 0.35, 0.5),
    "half_life_days": (180.0, 270.0, 365.0, 540.0, 730.0),
    "cross_league_half_life_days": (365.0, 540.0, 730.0, 1095.0),
    "l2_team": (0.1, 0.15, 0.25, 0.4, 0.75, 1.25, 2.0, 3.0),
    "l2_league": (0.2, 0.5, 1.0, 2.0),
    "cup_weight": (0.5, 0.75, 1.0),
    "friendly_weight": (0.3, 0.5, 1.0),
    "rating_scale": (0.95, 1.0, 1.05, 1.1, 1.15, 1.2, 1.25),
}


def tune_hyperparameters(
    matches: Sequence[MatchInput],
    teams: Sequence[TeamInput],
    current_params: ModelParams,
    eval_dates: Sequence[datetime],
    step_days: int = 30,
    min_improvement: float = 0.0002,
    search_grid: dict[str, tuple[float, ...]] | None = None,
    min_team_matches: int = 1,
    min_league_bridges: int = 1,
) -> TuneOutcome:
    grid = search_grid or DEFAULT_SEARCH_GRID
    eval_kw = dict(step_days=step_days, min_team_matches=min_team_matches, min_league_bridges=min_league_bridges)
    baseline = walk_forward_evaluate(matches, teams, eval_dates, current_params, **eval_kw)
    logging.info("  baseline -> log_loss=%.5f rps=%.5f (n=%d)", baseline.log_loss, baseline.rps, baseline.matches_count)
    best_params, best_metrics = current_params, baseline

    for field, candidates in grid.items():
        cur_val = getattr(best_params, field)
        for val in candidates:
            if val == cur_val:
                continue
            trial = best_params.model_copy(update={field: val})
            metrics = walk_forward_evaluate(matches, teams, eval_dates, trial, **eval_kw)
            logging.info("  trial %s=%s -> log_loss=%.5f rps=%.5f (n=%d)", field, val, metrics.log_loss, metrics.rps, metrics.matches_count)
            if metrics.matches_count > 0 and metrics.log_loss < best_metrics.log_loss:
                best_params, best_metrics = trial, metrics

    should_promote = best_metrics.matches_count > 0 and (baseline.log_loss - best_metrics.log_loss) > min_improvement
    return TuneOutcome(best_params, best_metrics, baseline, should_promote)

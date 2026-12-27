from __future__ import annotations

from datetime import datetime, timedelta, timezone

import numpy as np
import pytest

from football.config import ModelParams
from football.model.calibration import evaluate_predictions
from football.model.probs import expected_goals, kelly_fraction, match_probs, score_matrix, team_rating
from football.model.solver import MatchInput, TeamInput, _hierarchical_reg, fit_dixon_coles
from football.model.target import calibrate_targets, late_leading_adjusted_goals
from football.model.tune import tune_hyperparameters


def test_score_matrix_handicap_and_kelly():
    mat = score_matrix(1.6, 1.1, rho=-0.06)
    assert mat.shape == (13, 13)
    assert np.isclose(mat.sum(), 1.0, atol=1e-9)
    assert np.all(mat >= 0)

    ph, pd, pa = match_probs(1.6, 1.1, "0", -0.06)
    assert np.isclose(ph + pd + pa, 1.0, atol=1e-9)
    assert ph > pa

    # Asian handicap +0.5 means home wins on win or draw
    ah_h, ah_d, ah_a = match_probs(1.6, 1.1, "+0.5", -0.06)
    assert np.isclose(ah_h, ph + pd, atol=1e-9)
    assert np.isclose(ah_d, 0.0, atol=1e-9)
    assert np.isclose(ah_a, pa, atol=1e-9)

    edge, stake = kelly_fraction(0.55, 2.1, fraction=0.25, max_stake=0.05)
    assert edge > 0 and 0 < stake <= 0.05
    assert kelly_fraction(0.40, 2.0)[1] == 0.0


def test_target_auto_calibration_and_late_goal_discount():
    # Leading by 2 at 90' gets full 0.4 discount -> 1 + 0.6 = 1.6
    h_adj, a_adj = late_leading_adjusted_goals(2, 0, ["20", "90+3"], [], late_goal_discount=0.4)
    assert np.isclose(h_adj, 1.6)
    assert np.isclose(a_adj, 0.0)

    # Auto xG calibration removes systematic xG scale bias (e.g. xG inflated by 1.25x)
    hg = np.array([2.0, 1.0, 0.0, 3.0])
    ag = np.array([1.0, 1.0, 1.0, 0.0])
    h_out, a_out = calibrate_targets(hg, ag, hg * 0.95, ag * 0.95, hg * 1.25, ag * 1.25, xg_weight=0.6)
    assert np.isclose(h_out.sum() + a_out.sum(), hg.sum() + ag.sum(), atol=1e-9)


def test_hierarchical_regularization_gradient_exact():
    values = np.array([0.5, -0.2, 0.1, -0.8, 0.3, 0.4])
    group_ids = np.array([0, 0, 0, 1, 1, -1], dtype=np.int32)
    group_counts = np.array([3.0, 2.0])
    loss, grad = _hierarchical_reg(values, group_ids, group_counts, l2_team=0.8, l2_group_prior=0.2)

    eps = 1e-6
    num_grad = np.zeros_like(values)
    for i in range(len(values)):
        v_p, v_m = values.copy(), values.copy()
        v_p[i] += eps
        v_m[i] -= eps
        l_p, _ = _hierarchical_reg(v_p, group_ids, group_counts, 0.8, 0.2)
        l_m, _ = _hierarchical_reg(v_m, group_ids, group_counts, 0.8, 0.2)
        num_grad[i] = (l_p - l_m) / (2 * eps)

    assert loss > 0
    assert np.allclose(grad, num_grad, atol=1e-6)


def test_solver_ordering_league_shrinkage_and_bfs_isolation():
    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    teams = [
        TeamInput("A", "EPL"),
        TeamInput("B", "EPL"),
        TeamInput("C", "EPL"),
        TeamInput("NEW_EPL", "EPL"),
        TeamInput("ISO1", "RUS"),
        TeamInput("ISO2", "RUS"),
    ]
    matches: list[MatchInput] = []
    mid = 1
    for day in range(1, 20):
        dt = now - timedelta(days=day * 5)
        # Main connected component: A > B > C
        matches.append(MatchInput(mid, "England", "A", "B", dt, 3, 1)); mid += 1
        matches.append(MatchInput(mid, "England", "B", "A", dt, 0, 2)); mid += 1
        matches.append(MatchInput(mid, "England", "B", "C", dt, 2, 0)); mid += 1
        matches.append(MatchInput(mid, "England", "C", "B", dt, 0, 1)); mid += 1
        matches.append(MatchInput(mid, "England", "A", "C", dt, 4, 0)); mid += 1
        # Disconnected Russian island
        matches.append(MatchInput(mid, "Russia", "ISO1", "ISO2", dt, 2, 1)); mid += 1
    # NEW_EPL played only 1 neutral draw against B
    matches.append(MatchInput(mid, "England", "NEW_EPL", "B", now - timedelta(days=2), 1, 1, is_neutral=True))

    res = fit_dixon_coles(matches, teams, as_of=now, params=ModelParams())
    assert res.converged
    by_id = {t.id: t for t in res.teams}

    assert by_id["A"].rating > by_id["B"].rating > by_id["C"].rating
    assert by_id["A"].rank == 1
    assert by_id["A"].in_team_rating and by_id["B"].in_team_rating
    assert not by_id["ISO1"].in_team_rating and by_id["ISO1"].rank is None
    assert not by_id["ISO2"].in_team_rating and by_id["ISO2"].rank is None

    # Neutral venue eliminates home advantage
    he_n, ae_n = expected_goals(0.3, 0.15, 0.2, -0.1, 0.2, -0.1, is_neutral=True)
    he_h, ae_h = expected_goals(0.3, 0.15, 0.2, -0.1, 0.2, -0.1, is_neutral=False)
    assert np.isclose(he_n, ae_n) and he_h > ae_h
    assert team_rating(0.5, -0.3)[2] > team_rating(-0.2, 0.3)[2]


def test_calibration_metrics_and_tune_guardrail():
    probs = np.array([[0.7, 0.2, 0.1], [0.2, 0.5, 0.3], [0.1, 0.2, 0.7]])
    outcomes = np.array([0, 1, 2])
    summary = evaluate_predictions(probs, outcomes)
    assert summary.matches_count == 3
    assert summary.accuracy == pytest.approx(1.0)
    assert 0 < summary.log_loss < 0.6
    assert 0 < summary.rps < 0.2
    assert len(summary.bins) > 0

    now = datetime(2026, 12, 1, tzinfo=timezone.utc)
    teams = [TeamInput("A", "L1"), TeamInput("B", "L1"), TeamInput("C", "L1"), TeamInput("D", "L1")]
    matches = []
    mid = 1
    for w in range(30):
        dt = now - timedelta(days=(30 - w) * 7)
        matches.append(MatchInput(mid, "L1", "A", "D", dt, 3, 0)); mid += 1
        matches.append(MatchInput(mid, "L1", "B", "C", dt, 2, 1)); mid += 1
        matches.append(MatchInput(mid, "L1", "C", "D", dt, 1, 0)); mid += 1
    eval_dates = [now - timedelta(days=60), now - timedelta(days=30)]

    # Impossible improvement threshold guarantees guardrail blocks promotion
    outcome = tune_hyperparameters(
        matches,
        teams,
        ModelParams(),
        eval_dates,
        min_improvement=10.0,
        search_grid={"l2_team": (0.4, 1.2)},
    )
    assert outcome.best_metrics.matches_count > 0
    assert not outcome.should_promote

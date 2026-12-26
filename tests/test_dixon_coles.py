from __future__ import annotations

import math
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src" / "shared"))

from model.probs import expected_goals, match_probs, score_matrix, team_rating_metrics  # noqa: E402
from model.solver import MatchObservation, TeamSpec, fit_dixon_coles  # noqa: E402


def test_score_matrix_is_valid_distribution():
    for rho in (-0.10, -0.05, 0.0, 0.05):
        mat = score_matrix(2.1, 1.2, rho=rho)
        assert np.all(mat >= 0.0)
        assert math.isclose(float(mat.sum()), 1.0, rel_tol=1e-9)


def test_match_probs_and_asian_handicap():
    h, d, a = match_probs(1.4, 1.4, handicap="0", rho=-0.05)
    assert math.isclose(h + d + a, 1.0, rel_tol=1e-9)
    assert math.isclose(h, a, rel_tol=1e-9)

    sh, sp, sa = match_probs(1.6, 1.2, handicap="-0.5/-1", rho=-0.05)
    assert math.isclose(sh + sp + sa, 1.0, rel_tol=1e-9)
    assert sp > 0.0


def test_expected_goals_neutral_venue():
    h_home, a_home = expected_goals(0.3, 0.15, 0.2, -0.1, 0.2, -0.1, is_neutral=False)
    h_neut, a_neut = expected_goals(0.3, 0.15, 0.2, -0.1, 0.2, -0.1, is_neutral=True)
    assert h_home > a_home
    assert math.isclose(h_neut, a_neut, rel_tol=1e-9)


def test_fit_dixon_coles_ordering_centering_and_regularization():
    rng = np.random.default_rng(123)
    true_off = {"A": 0.45, "B": 0.15, "C": -0.15, "D": -0.45}
    true_def = {"A": -0.40, "B": -0.10, "C": 0.15, "D": 0.35}
    matches = []
    mid = 1
    for _ in range(12):
        for h in true_off:
            for a in true_off:
                if h == a:
                    continue
                is_neutral = mid % 7 == 0
                ha = 0.0 if is_neutral else 0.14
                hg = int(rng.poisson(math.exp(0.3 + ha + true_off[h] + true_def[a])))
                ag = int(rng.poisson(math.exp(0.3 - ha + true_off[a] + true_def[h])))
                matches.append(
                    MatchObservation(mid, "L", h, a, float(hg), float(ag), 1.0, is_neutral, hg, ag)
                )
                mid += 1

    teams = [TeamSpec(k, in_team_rating=True) for k in true_off]
    res = fit_dixon_coles(matches, teams, ["L"], l2_team=0.5)
    assert res.converged
    assert abs(sum(t.offence for t in res.teams)) < 1e-6
    assert abs(sum(t.defence for t in res.teams)) < 1e-6
    assert [t.id for t in sorted(res.teams, key=lambda t: t.offence - t.defence, reverse=True)] == [
        "A",
        "B",
        "C",
        "D",
    ]

    # Small-sample team shrinks more under stronger L2 regularization
    small_matches = [
        MatchObservation(1, "L", "A", "B", 1.5, 1.2, 1.0, False, 2, 1),
        MatchObservation(2, "L", "X", "B", 5.0, 0.0, 1.0, False, 5, 0),
    ]
    small_teams = [TeamSpec("A"), TeamSpec("B"), TeamSpec("X")]
    x_strong = next(t for t in fit_dixon_coles(small_matches, small_teams, ["L"], l2_team=2.0).teams if t.id == "X")
    x_weak = next(t for t in fit_dixon_coles(small_matches, small_teams, ["L"], l2_team=0.05).teams if t.id == "X")
    assert abs(x_strong.offence) < abs(x_weak.offence)


def test_team_rating_monotonic():
    elite = team_rating_metrics(0.70, -0.65)["rating"]
    avg = team_rating_metrics(0.0, 0.0)["rating"]
    weak = team_rating_metrics(-0.65, 0.60)["rating"]
    assert elite > avg > weak
    assert 45.0 < avg < 55.0

from __future__ import annotations

from pathlib import Path
import random
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src" / "shared"))
sys.path.insert(0, str(ROOT / "src" / "function" / "simulate_tournament"))
sys.path.insert(0, str(ROOT / "src" / "function" / "solver"))

from simulation.models.match import Match  # noqa: E402
from simulation.models.team import Team  # noqa: E402
from simulation.tournaments.tournament import Tournament  # noqa: E402
from solver.models import Match as SolverMatch, Team as SolverTeam  # noqa: E402
from solver.solver import solver as run_solver  # noqa: E402


def test_cup_match_always_produces_winner():
    home = Team("Home", offence=0.2, defence=-0.1)
    away = Team("Away", offence=-0.1, defence=0.1)
    random.seed(7)

    # Regular win finishes in 90 mins without extra time
    m1 = Match(home, away)
    with patch("simulation.models.match._sample_scoreline", side_effect=[(2, 0)]):
        m1.simulate(avg_goal=0.3, home_adv=0.12, is_cup=True, rho=-0.05)
    assert m1.is_complete and m1.winning_team == home

    # Draw after 90 mins and extra time resolves via penalties
    m2 = Match(home, away)
    with patch("simulation.models.match._sample_scoreline", side_effect=[(1, 1), (0, 0)]):
        m2.simulate(avg_goal=0.3, home_adv=0.0, is_cup=True, rho=-0.05)
    assert m2.is_complete and m2.winning_team in (home, away)


def test_two_leg_aggregate_incomplete_has_no_winner():
    a, b = Team("A", 0.2, -0.2), Team("B", -0.1, 0.1)
    leg1 = Match(a, b, status="complete", home_score=2, away_score=0)
    leg2 = Match(b, a, status="incomplete", home_score=0, away_score=0)
    agg = leg1 + leg2
    assert not agg.is_complete
    assert agg.winning_team is None


def test_season_simulation_probabilities_sum_to_one():
    teams = {
        1: Team(1, 0.45, -0.35),
        2: Team(2, 0.15, -0.10),
        3: Team(3, -0.15, 0.15),
        4: Team(4, -0.45, 0.35),
    }
    matches = [Match(teams[i], teams[j]) for i in teams for j in teams if i != j]
    tourney = Tournament(0.3, 0.12, teams, matches={"Season": matches}, rho=-0.05)
    tourney.set_rounds({"Season": {"format": "Season", "h2h": False, "leg": 2}})
    tourney.simulate(no_of_simulations=400)

    res = {row["team"]: row for row in tourney.result}
    assert abs(sum(row["positions"].get("_1", 0.0) for row in res.values()) - 1.0) < 1e-6
    assert res[1]["positions"].get("_1", 0.0) > res[4]["positions"].get("_1", 0.0)


def test_solver_function_output_shape():
    out = run_solver(
        matches=[
            SolverMatch(1, "EPL", "A", "B", 2.1, 0.8, 1.0, False, 2, 1),
            SolverMatch(2, "EPL", "B", "A", 0.9, 1.7, 1.0, False, 1, 2),
        ],
        teams=[SolverTeam("A"), SolverTeam("B")],
        leagues=["EPL"],
    )
    assert set(out.keys()) == {"leagues", "teams"}
    assert set(out["leagues"][0].keys()) == {"division", "avg_goal", "home_adv", "rho"}
    assert set(out["teams"][0].keys()) == {"id", "offence", "defence"}

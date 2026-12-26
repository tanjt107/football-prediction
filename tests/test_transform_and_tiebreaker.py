from __future__ import annotations

import importlib.util
import math
import os
from pathlib import Path
import sys
import types
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src" / "shared"))
sys.path.insert(0, str(ROOT / "src" / "function" / "simulate_tournament"))

from simulation.models.match import Match  # noqa: E402
from simulation.models.team import Team  # noqa: E402
from simulation.tournaments.season import Season  # noqa: E402


def _load_transform_module():
    gcp_pkg = types.ModuleType("gcp")
    gcp_pkg.storage = types.ModuleType("gcp.storage")
    gcp_logging = types.ModuleType("gcp.logging")
    gcp_logging.setup_logging = lambda: None

    fake_modules = {
        "gcp": gcp_pkg,
        "gcp.storage": gcp_pkg.storage,
        "gcp.logging": gcp_logging,
    }
    path = ROOT / "src" / "function" / "footystats_transform_matches" / "main.py"
    spec = importlib.util.spec_from_file_location("footystats_transform_main", path)
    mod = importlib.util.module_from_spec(spec)
    with patch.dict(os.environ, {"BUCKET_NAME": "test-bucket"}), patch.dict(
        sys.modules, fake_modules
    ):
        spec.loader.exec_module(mod)
    return mod


transform_mod = _load_transform_module()


def test_late_leading_goal_decay_and_stoppage_parsing():
    timings = transform_mod.get_goal_timings_dict(["90+3", "20"], [])
    assert [t[0] for t in timings] == [20, 90]
    home_adj, away_adj = transform_mod.reduce_goal_value(timings, more_player_team=None)
    assert math.isclose(home_adj, 1.5, rel_tol=1e-9) and away_adj == 0.0

    eq_timings = transform_mod.get_goal_timings_dict(["20"], ["90"])
    h2, a2 = transform_mod.reduce_goal_value(eq_timings, more_player_team=None)
    assert math.isclose(h2, 1.0, rel_tol=1e-9) and math.isclose(a2, 1.0, rel_tol=1e-9)


def test_transform_match_xg_and_red_card():
    res = transform_mod.transform_match(
        {
            "id": 1001,
            "homeGoalCount": 2,
            "awayGoalCount": 0,
            "homeGoals": ["30", "90"],
            "awayGoals": [],
            "goal_timings_recorded": 1,
            "card_timings_recorded": 1,
            "team_a_red_cards": 0,
            "team_b_red_cards": 1,
            "total_xg": 2.4,
            "team_a_xg": 1.8,
            "team_b_xg": 0.6,
        }
    )
    assert res["home_adj"] < 1.5 * 1.05
    assert res["away_adj"] == 0.0
    assert res["away_avg"] > 0.0


def test_season_tiebreaker_h2h_vs_goal_diff():
    a, b, c, d = Team("A", 0.0, 0.0), Team("B", 0.0, 0.0), Team("C", 0.0, 0.0), Team("D", 0.0, 0.0)
    matches = [
        Match(a, b, status="complete", home_score=1, away_score=0),
        Match(b, c, status="complete", home_score=5, away_score=0),
        Match(a, d, status="complete", home_score=0, away_score=0),
        Match(b, d, status="complete", home_score=1, away_score=1),
    ]

    gd_season = Season([a, b, c, d], avg_goal=0.3, home_adv=0.1, matches=matches, h2h=False)
    for m in matches:
        m.log_teams_table()
    assert [t.name for t in gd_season.positions][:2] == ["B", "A"]

    for t in (a, b, c, d):
        t.reset()
    h2h_season = Season([a, b, c, d], avg_goal=0.3, home_adv=0.1, matches=matches, h2h=True)
    for m in matches:
        m.log_teams_table()
    assert [t.name for t in h2h_season.positions][:2] == ["A", "B"]

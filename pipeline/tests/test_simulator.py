from __future__ import annotations

import numpy as np

from football.config import CupSimConfig
from football.model.simulator import SimMatch, SimTeam, normalize_round_key, simulate_cup, simulate_knockout_bracket, simulate_league
from football.runner import _resolve_cup_bracket, _select_cup_stages


def test_league_simulation_probabilities_sum_to_one():
    teams = [
        SimTeam(1, offence=0.6, defence=-0.5),
        SimTeam(2, offence=0.1, defence=0.0),
        SimTeam(3, offence=-0.1, defence=0.1),
        SimTeam(4, offence=-0.5, defence=0.5),
    ]
    matches = [
        SimMatch(a.team_id, b.team_id)
        for a in teams
        for b in teams
        if a.team_id != b.team_id
    ]
    res = simulate_league(teams, matches, avg_goal=0.3, home_adv=0.12, rho=-0.05, n_sims=4000, seed=7)
    by_id = {r.team_id: r for r in res}

    for r in res:
        assert np.isclose(sum(r.positions.values()), 1.0, atol=1e-2)
    assert np.isclose(sum(r.positions.get("_1", 0.0) for r in res), 1.0, atol=1e-2)
    assert by_id[1].positions["_1"] > by_id[4].positions.get("_1", 0.0)
    assert by_id[1].projected_points > by_id[4].projected_points


def test_split_league_and_group_simulation():
    teams = [
        SimTeam(1, 0.4, -0.3, group="A"),
        SimTeam(2, 0.0, 0.0, group="A"),
        SimTeam(3, 0.3, -0.2, group="B"),
        SimTeam(4, -0.4, 0.3, group="B"),
    ]
    matches = [SimMatch(1, 2), SimMatch(2, 1), SimMatch(3, 4), SimMatch(4, 3)]
    grouped = simulate_league(teams, matches, avg_goal=0.3, home_adv=0.12, rho=-0.05, n_sims=2000, seed=1)
    assert np.isclose(
        sum(r.positions.get("_1", 0.0) for r in grouped if r.group == "A"), 1.0, atol=1e-2
    )

    split_teams = [SimTeam(i, 0.3 - 0.15 * i, -0.2 + 0.1 * i) for i in range(1, 5)]
    split_matches = [SimMatch(a.team_id, b.team_id) for a in split_teams for b in split_teams if a.team_id != b.team_id]
    split_res = simulate_league(
        split_teams, split_matches, avg_goal=0.3, home_adv=0.12, rho=-0.05, n_sims=1000, seed=2, split_size=2
    )
    assert np.isclose(sum(r.positions.get("_1", 0.0) for r in split_res), 1.0, atol=1e-2)


def test_knockout_bracket_probabilities():
    teams = [
        SimTeam(1, offence=0.7, defence=-0.5),
        SimTeam(2, offence=-0.3, defence=0.3),
        SimTeam(3, offence=0.2, defence=-0.1),
        SimTeam(4, offence=-0.4, defence=0.4),
    ]
    rounds = simulate_knockout_bracket(
        teams,
        initial_pairs=[(1, 2), (3, 4)],
        round_names=["semi_finals", "final"],
        avg_goal=0.3,
        home_adv=0.12,
        rho=-0.05,
        two_legs_rounds={"semi_finals"},
        n_sims=4000,
        seed=9,
    )
    assert np.isclose(sum(r.get("winner", 0.0) for r in rounds.values()), 1.0, atol=1e-2)
    assert np.isclose(sum(r.get("final", 0.0) for r in rounds.values()), 2.0, atol=1e-2)
    assert rounds[1]["winner"] > rounds[2].get("winner", 0.0)


def test_simulate_cup_swiss_and_groups():
    # 24-team Swiss (UCL-style)
    swiss_teams = [SimTeam(i, 0.5 - 0.04 * i, -0.4 + 0.03 * i) for i in range(1, 25)]
    swiss_matches = [SimMatch(i, (i % 24) + 1) for i in range(1, 25)]
    cols, outs = simulate_cup(swiss_teams, swiss_matches, [("League", [t.team_id for t in swiss_teams])], 0.3, 0.12, -0.05, n_sims=500, seed=3)
    assert cols == ["playoff", "r16", "qf", "sf", "final", "winner"]
    assert np.isclose(sum(o.rounds.get("winner", 0.0) for o in outs), 1.0, atol=2e-2)

    # 4 groups of 4 (ACL2-style)
    g_teams = [SimTeam(i, 0.4 - 0.05 * i, -0.3 + 0.04 * i) for i in range(1, 17)]
    groups = [(f"G{g}", list(range(g * 4 + 1, g * 4 + 5))) for g in range(4)]
    g_matches = [SimMatch(a, b) for _, tids in groups for a in tids for b in tids if a < b]
    cols2, outs2 = simulate_cup(g_teams, g_matches, groups, 0.3, 0.12, -0.05, n_sims=500, seed=4)
    assert cols2 == ["qf", "sf", "final", "winner"]
    assert np.isclose(sum(o.rounds.get("winner", 0.0) for o in outs2), 1.0, atol=2e-2)
    assert {o.group for o in outs2} == {"G0", "G1", "G2", "G3"}

    # Drawn knockout round with 1st-leg result (4 ties = QF)
    ko_ms = [
        SimMatch(1, 2, home_goals=3, away_goals=0), SimMatch(2, 1),
        SimMatch(3, 4), SimMatch(4, 3),
        SimMatch(5, 6), SimMatch(6, 5),
        SimMatch(7, 8), SimMatch(8, 7),
    ]
    cols3, outs3 = simulate_cup(g_teams, g_matches, groups, 0.3, 0.12, -0.05, n_sims=600, seed=5, ko_matches=ko_ms, ko_round_name="Quarter-finals")
    assert cols3 == ["qf", "sf", "final", "winner"]
    by_id3 = {o.team_id: o for o in outs3}
    assert by_id3[1].rounds.get("qf") == 1.0
    assert by_id3[9].rounds == {}
    assert by_id3[1].rounds.get("sf", 0.0) > 0.9
    assert np.isclose(sum(o.rounds.get("winner", 0.0) for o in outs3), 1.0, atol=2e-2)

    # AFC Champions League Elite (East + West 8+ teams each)
    acl_teams = [SimTeam(i, 0.4 - 0.03 * i, -0.3 + 0.02 * i) for i in range(1, 17)]
    acl_groups = [("East", list(range(1, 9))), ("West", list(range(9, 17)))]
    acl_matches = [SimMatch(i, i + 1) for i in range(1, 8)] + [SimMatch(i, i + 1) for i in range(9, 16)]
    cols4, outs4 = simulate_cup(acl_teams, acl_matches, acl_groups, 0.3, 0.12, -0.05, n_sims=500, seed=6)
    assert cols4 == ["r16", "qf", "sf", "final", "winner"]
    assert {o.group for o in outs4} == {"East", "West"}
    assert np.isclose(sum(o.rounds.get("winner", 0.0) for o in outs4), 1.0, atol=2e-2)

    # Drawn single-tie Final
    cols5, outs5 = simulate_cup(g_teams, g_matches, groups, 0.3, 0.12, -0.05, n_sims=500, seed=7, ko_matches=[SimMatch(1, 2, is_neutral=True)], ko_round_name="Final")
    assert cols5 == ["final", "winner"]
    by_id5 = {o.team_id: o for o in outs5}
    assert by_id5[1].rounds.get("final") == 1.0 and by_id5[2].rounds.get("final") == 1.0
    assert np.isclose(by_id5[1].rounds.get("winner", 0.0) + by_id5[2].rounds.get("winner", 0.0), 1.0, atol=1e-2)


def test_cup_config_stage_selection_and_bracket():
    assert normalize_round_key("Quarter-finals") == "qf"
    assert normalize_round_key("8th Finals") == "r16"
    assert normalize_round_key("Semi-finals") == "sf"

    # Mimics UEFA Nations League where League D appears before League A and Play-offs/3rd Place exist
    stages = [
        {"round": "League D", "round_id": 100, "teams": [], "groups": [{"name": "Group 1", "teams": [91, 92, 93]}]},
        {
            "round": "League A",
            "round_id": 200,
            "teams": [],
            "groups": [
                {"name": "Group 1", "teams": [1, 2, 9, 10]},
                {"name": "Group 2", "teams": [3, 4, 11, 12]},
                {"name": "Group 3", "teams": [5, 6, 13, 14]},
                {"name": "Group 4", "teams": [7, 8, 15, 16]},
            ],
        },
        {"round": "Play-offs A/B", "round_id": 300, "teams": [], "groups": []},
        {"round": "Quarter-finals", "round_id": 400, "teams": [], "groups": []},
        {"round": "Semi-finals", "round_id": 500, "teams": [], "groups": []},
        {"round": "3rd Place Final", "round_id": 600, "teams": [], "groups": []},
        {"round": "Final", "round_id": 700, "teams": [], "groups": []},
    ]
    m_rows = [
        {"round_id": 200, "home_team_id": 1, "away_team_id": 2, "home_goals": 2, "away_goals": 0, "is_neutral": True},
        {"round_id": 300, "home_team_id": 9, "away_team_id": 91, "home_goals": None, "away_goals": None, "is_neutral": True},
        {"round_id": 400, "home_team_id": 1, "away_team_id": 2, "home_goals": None, "away_goals": None, "is_neutral": True},
        {"round_id": 400, "home_team_id": 2, "away_team_id": 1, "home_goals": None, "away_goals": None, "is_neutral": True},
        {"round_id": 400, "home_team_id": 3, "away_team_id": 4, "home_goals": None, "away_goals": None, "is_neutral": True},
        {"round_id": 400, "home_team_id": 4, "away_team_id": 3, "home_goals": None, "away_goals": None, "is_neutral": True},
        {"round_id": 400, "home_team_id": 5, "away_team_id": 6, "home_goals": None, "away_goals": None, "is_neutral": True},
        {"round_id": 400, "home_team_id": 6, "away_team_id": 5, "home_goals": None, "away_goals": None, "is_neutral": True},
        {"round_id": 400, "home_team_id": 7, "away_team_id": 8, "home_goals": None, "away_goals": None, "is_neutral": True},
        {"round_id": 400, "home_team_id": 8, "away_team_id": 7, "home_goals": None, "away_goals": None, "is_neutral": True},
        {"round_id": 600, "home_team_id": 2, "away_team_id": 4, "home_goals": None, "away_goals": None, "is_neutral": True},
    ]
    cfg = CupSimConfig(
        group_stage="League A",
        knockout_stages=["Quarter-finals", "Semi-finals", "Final"],
        format="groups",
        two_legs_rounds=["qf"],
        neutral_rounds=["sf", "final"],
        bracket={"qf": [["Team1", "Team2"], ["Team5", "Team6"], ["Team3", "Team4"], ["Team7", "Team8"]]},
    )
    selected = _select_cup_stages(stages, m_rows, cfg)
    assert selected is not None
    groups_map, stage_ms, ko_ms, ko_name = selected
    assert len(groups_map) == 4 and groups_map[0][0] == "Group 1" and groups_map[0][1][0] == 1
    assert len(stage_ms) == 1
    assert ko_name == "Quarter-finals" and ko_ms is not None and len(ko_ms) == 8

    # Bracket ordering: make Team 1 and Team 5 dominant; when paired on the SAME SF half vs OPPOSITE halves,
    # their combined probability of reaching the Final changes significantly.
    t_rows = [{"id": i, "solver_id": f"Team{i}"} for i in range(1, 17)]
    teams = [
        SimTeam(i, offence=1.2 if i in (1, 5) else -0.4, defence=-1.2 if i in (1, 5) else 0.4)
        for i in range(1, 17)
    ]
    same_half = _resolve_cup_bracket(cfg.bracket, t_rows)
    opp_half = _resolve_cup_bracket(
        {"qf": [["Team1", "Team2"], ["Team3", "Team4"], ["Team5", "Team6"], ["Team7", "Team8"]]},
        t_rows,
    )
    cols_same, outs_same = simulate_cup(
        teams, stage_ms, groups_map, 0.2, 0.12, -0.05, n_sims=2000, seed=11,
        ko_matches=ko_ms, ko_round_name=ko_name,
        cup_format=cfg.format, two_legs_rounds=cfg.two_legs_rounds, neutral_rounds=cfg.neutral_rounds, ko_bracket=same_half,
    )
    cols_opp, outs_opp = simulate_cup(
        teams, stage_ms, groups_map, 0.2, 0.12, -0.05, n_sims=2000, seed=11,
        ko_matches=ko_ms, ko_round_name=ko_name,
        cup_format=cfg.format, two_legs_rounds=cfg.two_legs_rounds, neutral_rounds=cfg.neutral_rounds, ko_bracket=opp_half,
    )
    assert cols_same == ["qf", "sf", "final", "winner"]
    assert cols_opp == ["qf", "sf", "final", "winner"]
    by_same = {o.team_id: o for o in outs_same}
    by_opp = {o.team_id: o for o in outs_opp}
    # When Team 1 & Team 5 meet in SF, at most one can reach Final (sum <= 1.0);
    # when on opposite halves, both usually reach Final (sum > 1.5).
    assert by_same[1].rounds["final"] + by_same[5].rounds["final"] <= 1.01
    assert by_opp[1].rounds["final"] + by_opp[5].rounds["final"] > 1.5
    assert np.isclose(sum(o.rounds.get("winner", 0.0) for o in outs_same), 1.0, atol=2e-2)
    assert by_same[9].rounds == {}

from __future__ import annotations

import numpy as np

from football.config import CupSimConfig
from football.model.simulator import SimMatch, SimMatchImportance, SimTeam, normalize_round_key, simulate_cup, simulate_league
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


def test_league_match_importance_scenarios_and_drama():
    # 4-team mini-league on the final matchday:
    # Team 1 & Team 2 tied on 10 pts fighting for Title; Team 3 & Team 4 tied on 1 pt fighting Relegation (bottom 1).
    teams = [
        SimTeam(1, offence=0.2, defence=-0.2, correction=10.0),
        SimTeam(2, offence=0.2, defence=-0.2, correction=10.0),
        SimTeam(3, offence=-0.2, defence=0.2, correction=1.0),
        SimTeam(4, offence=-0.2, defence=0.2, correction=1.0),
    ]
    matches = [
        SimMatch(1, 2, match_id=101),  # title decider
        SimMatch(3, 4, match_id=102),  # relegation decider
    ]
    imp: list[SimMatchImportance] = []
    simulate_league(
        teams, matches, avg_goal=0.3, home_adv=0.1, rho=-0.05, n_sims=4000, seed=42,
        top_spots=1, relegation_spots=1, importance_out=imp,
    )
    by_mid = {r.match_id: r for r in imp}
    assert set(by_mid.keys()) == {101, 102}

    title_m = by_mid[101]
    assert title_m.home is not None and title_m.away is not None
    assert title_m.home.target == "title" and title_m.away.target == "title"
    assert title_m.home.home_win > title_m.home.draw > title_m.home.away_win
    assert title_m.away.away_win > title_m.away.draw > title_m.away.home_win
    assert title_m.max_drama > 50.0

    rel_m = by_mid[102]
    assert rel_m.home is not None and rel_m.away is not None
    assert rel_m.home.target == "relegation" and rel_m.away.target == "relegation"
    # Winning reduces relegation risk (inverted direction)
    assert rel_m.home.home_win < rel_m.home.draw < rel_m.home.away_win
    assert rel_m.away.away_win < rel_m.away.draw < rel_m.away.home_win
    assert rel_m.max_drama > 50.0

    # Dead rubber: Team 1 already 10 pts ahead with 1 match left
    dead_teams = [
        SimTeam(1, offence=0.2, defence=-0.2, correction=20.0),
        SimTeam(2, offence=0.0, defence=0.0, correction=10.0),
        SimTeam(3, offence=0.0, defence=0.0, correction=10.0),
        SimTeam(4, offence=-0.2, defence=0.2, correction=0.0),
    ]
    dead_imp: list[SimMatchImportance] = []
    simulate_league(
        dead_teams, [SimMatch(1, 4, match_id=201)], avg_goal=0.3, home_adv=0.1, rho=-0.05, n_sims=2000, seed=42,
        top_spots=1, relegation_spots=1, importance_out=dead_imp,
    )
    assert dead_imp[0].max_drama == 0.0
    assert dead_imp[0].home is None and dead_imp[0].away is None


def test_cup_match_importance_final_and_two_leg_ko():
    g_teams = [SimTeam(i, 0.2 if i <= 4 else -0.2, -0.2 if i <= 4 else 0.2) for i in range(1, 9)]
    groups = [("G1", [1, 2, 3, 4]), ("G2", [5, 6, 7, 8])]
    g_matches = [SimMatch(1, 2, home_goals=1, away_goals=0)]

    # Single-leg neutral Final between evenly matched teams -> huge drama & 100% swing on winner
    final_imp: list[SimMatchImportance] = []
    simulate_cup(
        g_teams, g_matches, groups, 0.3, 0.12, -0.05, n_sims=3000, seed=7,
        ko_matches=[SimMatch(1, 2, is_neutral=True, match_id=501)],
        ko_round_name="Final",
        importance_out=final_imp,
    )
    assert len(final_imp) == 1
    f = final_imp[0]
    assert f.home is not None and f.away is not None
    assert f.home.target == "winner" and f.away.target == "winner"
    assert f.home.home_win == 1.0 and f.home.away_win == 0.0
    assert f.away.away_win == 1.0 and f.away.home_win == 0.0
    assert f.max_drama > 60.0

    # Two-leg QF: Tie 1 is 5-0 after 1st leg (low drama on 2nd leg) vs Tie 2 is 0-0 (high drama)
    ko_ms = [
        SimMatch(1, 2, home_goals=5, away_goals=0), SimMatch(2, 1, match_id=601),
        SimMatch(3, 4, home_goals=0, away_goals=0), SimMatch(4, 3, match_id=602),
        SimMatch(5, 6, home_goals=0, away_goals=0), SimMatch(6, 5, match_id=603),
        SimMatch(7, 8, home_goals=0, away_goals=0), SimMatch(8, 7, match_id=604),
    ]
    qf_imp: list[SimMatchImportance] = []
    simulate_cup(
        g_teams, g_matches, groups, 0.3, 0.12, -0.05, n_sims=3000, seed=8,
        ko_matches=ko_ms, ko_round_name="Quarter-finals", importance_out=qf_imp,
    )
    by_mid = {r.match_id: r for r in qf_imp}
    assert by_mid[602].max_drama > 50.0
    assert by_mid[601].max_drama < 15.0
    assert by_mid[602].home is not None and by_mid[602].home.target == "sf"


def test_pure_knockout_cup_league_cup_flow():
    stages = [
        {"round": "1st Round", "round_id": 10, "teams": [], "groups": []},
        {"round": "Quarter-finals", "round_id": 20, "teams": [], "groups": []},
        {"round": "Semi-finals", "round_id": 30, "teams": [], "groups": []},
        {"round": "Final", "round_id": 40, "teams": [], "groups": []},
    ]
    cfg = CupSimConfig(
        format="knockout",
        knockout_stages=["3rd Round", "8th Finals", "Quarter-finals", "Semi-finals", "Final"],
        two_legs_rounds=["sf"],
        neutral_rounds=["final"],
    )

    # Before 3rd Round exists -> cleanly skipped
    early_rows = [{"id": 1, "round_id": 10, "home_team_id": 1, "away_team_id": 2, "home_goals": 1, "away_goals": 0, "is_neutral": True}]
    assert _select_cup_stages(stages, early_rows, cfg) is None

    # Semi-finals (2 two-legged ties) picked over completed QF
    sf_rows = [
        {"id": 100, "round_id": 20, "home_team_id": 1, "away_team_id": 5, "home_goals": 3, "away_goals": 0, "is_neutral": True},
        {"id": 201, "round_id": 30, "home_team_id": 1, "away_team_id": 2, "home_goals": None, "away_goals": None, "is_neutral": True},
        {"id": 202, "round_id": 30, "home_team_id": 2, "away_team_id": 1, "home_goals": None, "away_goals": None, "is_neutral": True},
        {"id": 203, "round_id": 30, "home_team_id": 3, "away_team_id": 4, "home_goals": None, "away_goals": None, "is_neutral": True},
        {"id": 204, "round_id": 30, "home_team_id": 4, "away_team_id": 3, "home_goals": None, "away_goals": None, "is_neutral": True},
    ]
    selected = _select_cup_stages(stages, sf_rows, cfg)
    assert selected is not None
    groups_map, stage_ms, ko_ms, ko_name = selected
    assert stage_ms == []
    assert ko_name == "Semi-finals" and ko_ms is not None and len(ko_ms) == 4
    assert groups_map == [("Knockout", [1, 2, 3, 4])]

    teams = [
        SimTeam(1, offence=0.6, defence=-0.5),
        SimTeam(2, offence=0.1, defence=0.0),
        SimTeam(3, offence=0.4, defence=-0.3),
        SimTeam(4, offence=-0.2, defence=0.2),
    ]
    imp: list[SimMatchImportance] = []
    cols, outs = simulate_cup(
        teams, stage_ms, groups_map, 0.3, 0.1, -0.05, n_sims=3000, seed=13,
        ko_matches=ko_ms, ko_round_name=ko_name,
        cup_format=cfg.format, two_legs_rounds=cfg.two_legs_rounds, neutral_rounds=cfg.neutral_rounds,
        importance_out=imp,
    )
    assert cols == ["sf", "final", "winner"]
    assert len(outs) == 4
    assert all(o.group is None and o.projected_points == 0.0 and o.projected_gd == 0.0 for o in outs)
    assert all(o.rounds.get("sf") == 1.0 for o in outs)
    assert np.isclose(sum(o.rounds.get("final", 0.0) for o in outs), 2.0, atol=2e-2)
    assert np.isclose(sum(o.rounds.get("winner", 0.0) for o in outs), 1.0, atol=2e-2)
    assert len(imp) == 4 and all(r.max_drama > 10.0 and r.home is not None and r.home.target == "final" for r in imp)

    # 2-team Final also works cleanly
    final_rows = sf_rows + [
        {"id": 301, "round_id": 40, "home_team_id": 1, "away_team_id": 3, "home_goals": None, "away_goals": None, "is_neutral": True},
    ]
    sel_f = _select_cup_stages(stages, final_rows, cfg)
    assert sel_f is not None
    f_groups, f_stage, f_ko, f_name = sel_f
    assert f_name == "Final" and f_groups == [("Knockout", [1, 3])]
    f_imp: list[SimMatchImportance] = []
    f_cols, f_outs = simulate_cup(
        teams, f_stage, f_groups, 0.3, 0.1, -0.05, n_sims=2000, seed=14,
        ko_matches=f_ko, ko_round_name=f_name,
        cup_format=cfg.format, two_legs_rounds=cfg.two_legs_rounds, neutral_rounds=cfg.neutral_rounds,
        importance_out=f_imp,
    )
    assert f_cols == ["final", "winner"]
    assert len(f_outs) == 2
    assert np.isclose(sum(o.rounds.get("winner", 0.0) for o in f_outs), 1.0, atol=2e-2)
    assert len(f_imp) == 1 and f_imp[0].max_drama > 50.0

    # Non-power-of-2 ties in knockout mode returns empty instead of falling back to groups
    bad_ko = [SimMatch(1, 2), SimMatch(3, 4), SimMatch(5, 6)]
    bad_teams = teams + [SimTeam(5, 0.0, 0.0), SimTeam(6, 0.0, 0.0)]
    bad_cols, bad_outs = simulate_cup(
        bad_teams, [], [("Knockout", [1, 2, 3, 4, 5, 6])], 0.3, 0.1, -0.05, n_sims=500,
        ko_matches=bad_ko, ko_round_name="Weird", cup_format="knockout",
    )
    assert bad_cols == [] and bad_outs == []

from __future__ import annotations

import numpy as np

from football.model.simulator import SimMatch, SimTeam, simulate_cup, simulate_knockout_bracket, simulate_league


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

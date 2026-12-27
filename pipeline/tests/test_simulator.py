from __future__ import annotations

import numpy as np

from football.model.simulator import SimMatch, SimTeam, simulate_knockout_bracket, simulate_league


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

from __future__ import annotations

import logging
import os
from typing import Any, Iterable, Sequence

from model.solver import MatchObservation, TeamSpec, fit_dixon_coles


def solver(
    matches: Sequence[MatchObservation],
    teams: Iterable[TeamSpec],
    leagues: Iterable[str],
) -> dict[str, list[dict[str, Any]]]:
    l2_team = float(os.environ.get("L2_TEAM_REG", "0.75"))
    result = fit_dixon_coles(matches=matches, teams=teams, leagues=leagues, l2_team=l2_team)
    logging.info(
        "Solver finished: leagues=%d teams=%d rho=%.4f converged=%s",
        len(result.leagues),
        len(result.teams),
        result.rho,
        result.converged,
    )
    return {
        "leagues": [
            {
                "division": lg.division,
                "avg_goal": lg.avg_goal,
                "home_adv": lg.home_adv,
                "rho": lg.rho,
            }
            for lg in result.leagues
        ],
        "teams": [
            {
                "id": team.id,
                "offence": team.offence,
                "defence": team.defence,
            }
            for team in result.teams
        ],
    }

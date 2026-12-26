from __future__ import annotations

from gcp import bigquery
from model.solver import MatchObservation, TeamSpec


def get_matches_and_teams(_type: str, max_time: int) -> dict:
    data = bigquery.query_dict(
        query="SELECT * FROM `solver.get_matches`(@type, @max_time);",
        params={"type": _type, "max_time": max_time},
    )
    leagues = sorted({row["league_name"] for row in data})

    team_flags: dict[str, bool] = {}
    for row in data:
        h_id, a_id = str(row["home_id"]), str(row["away_id"])
        team_flags[h_id] = team_flags.get(h_id, False) or bool(row["home_team_in_rating"])
        team_flags[a_id] = team_flags.get(a_id, False) or bool(row["away_team_in_rating"])

    teams = [TeamSpec(id=tid, in_team_rating=flag) for tid, flag in sorted(team_flags.items())]
    matches = [
        MatchObservation(
            match_id=int(row["id"]),
            league=str(row["league_name"]),
            home_id=str(row["home_id"]),
            away_id=str(row["away_id"]),
            adjusted_home_goals=float(row["home_avg"]),
            adjusted_away_goals=float(row["away_avg"]),
            weight=float(row["recent"]),
            is_neutral=bool(row.get("no_home_away", 0)),
            actual_home_goals=(
                int(row["home_goal_count"]) if row.get("home_goal_count") is not None else None
            ),
            actual_away_goals=(
                int(row["away_goal_count"]) if row.get("away_goal_count") is not None else None
            ),
        )
        for row in data
    ]
    return {"leagues": leagues, "teams": teams, "matches": matches}

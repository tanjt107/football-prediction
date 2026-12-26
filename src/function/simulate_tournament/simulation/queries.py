from collections import defaultdict

from gcp import bigquery

from simulation.models import Match, Team


def get_avg_goal_home_adv(league: str) -> dict:
    return bigquery.query_dict(
        query="SELECT * FROM `simulation.get_avg_goal_home_adv`(@league);",
        params={"league": league},
    )[0]


def get_teams(league: str) -> dict[int, Team]:
    return {
        team["name"]: Team(**team)
        for team in bigquery.query_dict(
            query="SELECT * FROM `simulation.get_teams`(@league);",
            params={"league": league},
        )
    }


def get_matches(league: str, teams: dict[int, Team]) -> dict[str, list[Match]]:
    rounds: dict[str, list[Match]] = defaultdict(list)
    for row in bigquery.query_dict(
        query="SELECT * FROM `simulation.get_matches`(@league);",
        params={"league": league},
    ):
        rounds[row["round"]].append(
            Match(
                home_team=teams[row["homeId"]],
                away_team=teams[row["awayId"]],
                status=row["status"],
                home_score=row["homeGoalCount"],
                away_score=row["awayGoalCount"],
                is_neutral=bool(row.get("no_home_away", 0)),
            )
        )
    return rounds


def get_groups(league: str, teams: dict[int, Team]) -> dict[str, dict[str, list[Team]]]:
    rounds: dict[str, dict[str, list[Team]]] = defaultdict(lambda: defaultdict(list))
    for row in bigquery.query_dict(
        query="SELECT * FROM `simulation.get_groups`(@league);",
        params={"league": league},
    ):
        rounds[row["round"]][row["name"]].append(teams[row["id"]])
    return rounds

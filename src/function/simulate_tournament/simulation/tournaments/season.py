from collections import defaultdict
from dataclasses import dataclass

from simulation.models import Team, TieBreaker, Match


@dataclass
class Season:
    teams: list[Team]
    avg_goal: float
    home_adv: float
    matches: list[Match]
    h2h: bool = False
    leg: int = 2
    advance_to: str | dict[str, int] | None = None
    rho: float = 0.0

    @property
    def _home_adv(self):
        if self.leg == 1:
            return 0
        return self.home_adv

    @property
    def tiebreaker(self):
        return TieBreaker.h2h if self.h2h else TieBreaker.goal_diff

    @property
    def positions(self) -> list[Team]:
        points = defaultdict(list)
        for team in self.teams:
            points[team.table.points].append(team)

        if self.h2h:
            for teams in points.values():
                if len(teams) < 2:
                    continue
                for match in self.matches:
                    if match.home_team in teams and match.away_team in teams:
                        match.log_teams_table(h2h=True)

        return sorted(
            self.teams,
            key=self.tiebreaker,
            reverse=True,
        )

    def simulate(self):
        for match in self.matches:
            if not match.is_complete:
                match.simulate(self.avg_goal, self._home_adv, rho=self.rho)
            match.log_teams_table()

        for position, team in enumerate(self.positions, 1):
            team.log_sim_table()
            team.log_sim_positions(position)

    @property
    def advanced_teams(self) -> list[Team]:
        if not self.advance_to:
            return []

        teams = defaultdict(list)
        for name, positions in self.advance_to.items():
            teams[name].extend(
                self.positions[positions["start"] - 1 : positions["end"]]
            )
        return teams

    def reset(self):
        for match in self.matches:
            match.reset()
        for team in self.teams:
            team.reset()

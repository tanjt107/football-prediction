from __future__ import annotations

from bisect import bisect_left
from dataclasses import dataclass
import random

from model.probs import DEFAULT_MAX_GOALS, expected_goals, score_matrix

from .team import Team

_CDF_CACHE: dict[tuple[float, float, float], tuple[list[float], int]] = {}


def _sample_scoreline(home_exp: float, away_exp: float, rho: float) -> tuple[int, int]:
    key = (round(home_exp, 3), round(away_exp, 3), round(rho, 4))
    cached = _CDF_CACHE.get(key)
    if cached is None:
        flat = score_matrix(home_exp, away_exp, rho=rho, max_goals=DEFAULT_MAX_GOALS).ravel()
        cdf: list[float] = []
        acc = 0.0
        for p in flat:
            acc += float(p)
            cdf.append(acc)
        cdf[-1] = 1.0
        cached = (cdf, DEFAULT_MAX_GOALS + 1)
        if len(_CDF_CACHE) > 20000:
            _CDF_CACHE.clear()
        _CDF_CACHE[key] = cached

    cdf, width = cached
    idx = min(bisect_left(cdf, random.random()), len(cdf) - 1)
    return idx // width, idx % width


@dataclass
class Match:
    home_team: Team
    away_team: Team
    status: str = "incomplete"
    home_score: int = 0
    away_score: int = 0
    is_neutral: bool = False

    def __post_init__(self):
        self._status = self.status
        self._home_score = self.home_score
        self._away_score = self.away_score
        self._winning_team: Team | None = None

    def __repr__(self) -> str:
        if self.is_complete:
            return f"{self.home_team} {self.home_score}-{self.away_score} {self.away_team}"
        return f"{self.home_team} vs {self.away_team} ({self.status})"

    def __add__(self, other: "Match") -> "Match":
        if (self.home_team, self.away_team) != (other.away_team, other.home_team):
            raise ValueError
        status = "complete" if (self.is_complete and other.is_complete) else "incomplete"
        return Match(
            home_team=self.away_team,
            away_team=self.home_team,
            status=status,
            home_score=self.away_score + other.home_score,
            away_score=self.home_score + other.away_score,
            is_neutral=other.is_neutral,
        )

    @property
    def teams(self) -> tuple[Team, Team]:
        return (self.home_team, self.away_team)

    @property
    def is_complete(self) -> bool:
        return self.status == "complete"

    @property
    def is_draw(self) -> bool:
        return self.home_score == self.away_score

    @property
    def winning_team(self) -> Team | None:
        if not self.is_complete:
            return None
        if self.home_score > self.away_score:
            return self.home_team
        if self.away_score > self.home_score:
            return self.away_team
        return self._winning_team

    def _simulate(
        self,
        avg_goal: float,
        home_adv: float,
        extra_time: bool = False,
        rho: float = 0.0,
    ) -> None:
        home_exp, away_exp = expected_goals(
            avg_goal=avg_goal,
            home_adv=home_adv,
            home_offence=self.home_team.offence,
            home_defence=self.home_team.defence,
            away_offence=self.away_team.offence,
            away_defence=self.away_team.defence,
            is_neutral=self.is_neutral,
        )
        if extra_time:
            home_exp /= 3.0
            away_exp /= 3.0
        hg, ag = _sample_scoreline(home_exp, away_exp, 0.0 if extra_time else rho)
        self.home_score += hg
        self.away_score += ag

    def set_status_complete(self) -> None:
        self.status = "complete"

    def simulate(
        self,
        avg_goal: float,
        home_adv: float,
        is_cup: bool = False,
        rho: float = 0.0,
    ) -> None:
        self._simulate(avg_goal, home_adv, rho=rho)
        if is_cup and self.is_draw:
            self._simulate(avg_goal, home_adv, extra_time=True, rho=rho)
        if is_cup and self.is_draw:
            self._winning_team = random.choice([self.home_team, self.away_team])
        self.set_status_complete()

    def log_teams_table(self, h2h: bool = False) -> None:
        home_table = self.home_team.h2h_table if h2h else self.home_team.table
        away_table = self.away_team.h2h_table if h2h else self.away_team.table

        if self.winning_team == self.home_team:
            home_table.wins += 1
            away_table.losses += 1
        elif self.winning_team == self.away_team:
            away_table.wins += 1
            home_table.losses += 1
        else:
            home_table.draws += 1
            away_table.draws += 1

        home_table.scored += self.home_score
        away_table.scored += self.away_score
        home_table.conceded += self.away_score
        away_table.conceded += self.home_score

    def reset(self) -> None:
        self.status = self._status
        self.home_score = self._home_score
        self.away_score = self._away_score
        self._winning_team = None

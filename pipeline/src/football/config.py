from __future__ import annotations

from functools import lru_cache
from typing import Any, Literal

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class ModelParams(BaseModel):
    xg_weight: float = 0.6
    half_life_days: float = 150.0
    cross_league_half_life_days: float = 420.0
    cup_weight: float = 0.7
    friendly_weight: float = 0.5
    l2_team: float = 0.75
    l2_league: float = 0.5
    l2_home_adv: float = 1.0
    rating_scale: float = 1.0


class CupSimConfig(BaseModel):
    group_stage: str | None = None
    knockout_stages: list[str] | None = None
    format: Literal["swiss", "split_zones", "groups", "knockout"] | None = None
    qualify_per_group: int | None = None
    two_legs_rounds: list[str] | None = None
    neutral_rounds: list[str] | None = None
    bracket: dict[str, list[list[int | str]]] | None = None


DEFAULT_PARAMS: dict[Literal["Club", "International"], ModelParams] = {
    "Club": ModelParams(),
    "International": ModelParams(
        xg_weight=0.5,
        half_life_days=540.0,
        cross_league_half_life_days=540.0,
        cup_weight=1.0,
    ),
}

# (min_team_matches, min_league_bridges) per team_type
SOLVER_THRESHOLDS: dict[Literal["Club", "International"], tuple[int, int]] = {
    "Club": (8, 4),
    "International": (3, 1),
}

LEAGUE_SIM_DEFAULTS: dict[str, dict[str, int | str]] = {
    "Hong Kong Hong Kong Premier League": {"top_spots": 1, "relegation_spots": 1},
    "England Premier League": {"top_spots": 4, "relegation_spots": 3},
    "England Championship": {"top_spots": 2, "playoff_spots": 6, "relegation_spots": 3, "promo_playoff": "efl6"},
    "Spain La Liga": {"top_spots": 4, "relegation_spots": 3},
    "Italy Serie A": {"top_spots": 4, "relegation_spots": 3},
    "Germany Bundesliga": {"top_spots": 4, "relegation_spots": 2, "rel_playoff_spots": 1},
    "France Ligue 1": {"top_spots": 4, "relegation_spots": 2, "rel_playoff_spots": 1},
    "Japan J1 League": {"top_spots": 3, "relegation_spots": 3},
    "China Chinese Super League": {"top_spots": 3, "relegation_spots": 2},
    "China China League One": {"top_spots": 2, "relegation_spots": 2},
}

_SWISS_UEFA_CUP: dict[str, Any] = {
    "format": "swiss",
    "two_legs_rounds": ["playoff", "r16", "qf", "sf"],
    "neutral_rounds": ["final"],
}

_SINGLE_LEG_INTL_CUP: dict[str, Any] = {
    "format": "groups",
    "two_legs_rounds": [],
    "neutral_rounds": ["r32", "r16", "qf", "sf", "final"],
}

CUP_SIM_DEFAULTS: dict[str, dict[str, Any]] = {
    "Europe UEFA Champions League": _SWISS_UEFA_CUP,
    "Europe UEFA Europa League": _SWISS_UEFA_CUP,
    "Europe UEFA Europa Conference League": _SWISS_UEFA_CUP,
    "Asia AFC Champions League": {
        "format": "split_zones",
        "two_legs_rounds": ["r16"],
        "neutral_rounds": ["qf", "sf", "final"],
    },
    "Asia AFC Cup": {
        "format": "groups",
        "two_legs_rounds": ["r16", "qf", "sf"],
        "neutral_rounds": ["final"],
    },
    "England League Cup": {
        "format": "knockout",
        "knockout_stages": ["3rd Round", "8th Finals", "Quarter-finals", "Semi-finals", "Final"],
        "two_legs_rounds": ["sf"],
        "neutral_rounds": ["final"],
    },
    "International UEFA Nations League": {
        "group_stage": "League A",
        "knockout_stages": ["Quarter-finals", "Semi-finals", "Final"],
        "format": "groups",
        "qualify_per_group": 2,
        "two_legs_rounds": ["qf"],
        "neutral_rounds": ["sf", "final"],
        "bracket": {
            "qf": [
                ["Spain", "France"],
                ["Netherlands", "Portugal"],
                ["Belgium", "Germany"],
                ["Norway", "England"],
            ],
        },
    },
    "International World Cup": _SINGLE_LEG_INTL_CUP,
    "International UEFA Euro Championship": _SINGLE_LEG_INTL_CUP,
    "International AFC Asian Cup": _SINGLE_LEG_INTL_CUP,
}


LEAGUE_DISPLAY_ORDER: dict[str, int] = {
    "Hong Kong Hong Kong Premier League": 1,
    "Hong Kong Hong Kong FA Cup": 2,
    "Hong Kong Senior Shield": 3,
    "England Premier League": 4,
    "Spain La Liga": 5,
    "Italy Serie A": 6,
    "Germany Bundesliga": 7,
    "France Ligue 1": 8,
    "Europe UEFA Champions League": 9,
    "Europe UEFA Europa League": 10,
    "Europe UEFA Europa Conference League": 11,
    "Asia AFC Champions League": 12,
    "Asia AFC Cup": 13,
    "England FA Cup": 14,
    "England League Cup": 15,
    "England Championship": 16,
    "Japan J1 League": 17,
    "South Korea K League 1": 18,
    "Australia A-League": 19,
    "China Chinese Super League": 20,
    "China China League One": 21,
    "USA MLS": 22,
    "Netherlands Eredivisie": 23,
    "Portugal Liga NOS": 24,
    "International World Cup": 25,
    "International UEFA Euro Championship": 26,
    "International AFC Asian Cup": 27,
    "International UEFA Nations League": 28,
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = ""
    footystats_api_key: str = ""
    hkjc_proxy_url: str = ""
    github_token: str = ""
    github_repository: str = ""
    num_simulations: int = 10_000


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

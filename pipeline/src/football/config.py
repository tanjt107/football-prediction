from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import BaseModel
from pydantic_settings import BaseSettings, SettingsConfigDict


class ModelParams(BaseModel):
    xg_weight: float = 0.6
    late_goal_discount: float = 0.4
    half_life_days: float = 150.0
    cross_league_half_life_days: float = 420.0
    season_decay: float = 0.9
    cup_weight: float = 0.7
    friendly_weight: float = 0.5
    l2_team: float = 0.75
    l2_league: float = 0.5
    l2_home_adv: float = 1.0


DEFAULT_PARAMS: dict[Literal["Club", "International"], ModelParams] = {
    "Club": ModelParams(),
    "International": ModelParams(
        xg_weight=0.5,
        half_life_days=540.0,
        cross_league_half_life_days=540.0,
        season_decay=1.0,
        cup_weight=1.0,
    ),
}


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = ""
    footystats_api_key: str = ""
    hkjc_proxy_url: str = ""
    ai_gateway_api_key: str = ""
    llm_base_url: str = "https://ai-gateway.vercel.sh/v1"
    llm_model: str = "google/gemini-2.5-flash"
    num_simulations: int = 10_000


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()

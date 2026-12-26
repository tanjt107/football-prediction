from __future__ import annotations

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    status: str = "ok"
    data_source: str
    cache_ttl_seconds: int


class SimulationSummary(BaseModel):
    league_key: str
    name: str
    name_en: str
    transfermarkt_id: str | None = None
    category: str = "league"
    updated_at: str | None = None


class MetaResponse(BaseModel):
    data_source: str
    last_updated: str | None = None
    simulations: list[SimulationSummary] = Field(default_factory=list)


class ScheduleMatch(BaseModel):
    match_id: str
    kick_off_time: str
    league_name: str
    league_name_en: str
    league_transfermarkt_id: str | None = None
    home_name: str
    home_name_en: str
    home_transfermarkt_id: int | None = None
    away_name: str
    away_name_en: str
    away_transfermarkt_id: int | None = None
    home_rating: float | None = None
    away_rating: float | None = None
    home_exp: float | None = None
    away_exp: float | None = None
    prob_home: float | None = None
    prob_draw: float | None = None
    prob_away: float | None = None
    hkjc_home: float | None = None
    hkjc_draw: float | None = None
    hkjc_away: float | None = None
    is_neutral: bool = False
    update_at: str | None = None


class ResultMatch(BaseModel):
    match_id: str
    match_date: str
    league_name: str
    league_name_en: str
    league_transfermarkt_id: str | None = None
    home_name: str
    home_name_en: str
    home_transfermarkt_id: int | None = None
    away_name: str
    away_name_en: str
    away_transfermarkt_id: int | None = None
    prob_home: float | None = None
    prob_draw: float | None = None
    prob_away: float | None = None
    home_goals: int
    away_goals: int
    home_adj: float | None = None
    away_adj: float | None = None
    home_xg: float | None = None
    away_xg: float | None = None


class TeamRatingRow(BaseModel):
    rank: int
    rank_7d_diff: int | None = None
    solver_id: str
    team_type: str
    name: str
    name_en: str
    transfermarkt_id: int | None = None
    league_name: str | None = None
    league_name_en: str | None = None
    league_transfermarkt_id: str | None = None
    offence: float
    defence: float
    rating: float
    updated_at: str | None = None


class SimulationRow(BaseModel):
    team_id: int | None = None
    name: str
    name_en: str
    transfermarkt_id: int | None = None
    group: str | None = None
    rating: float | None = None
    offence: float | None = None
    defence: float | None = None
    projected_points: float | None = None
    projected_gd: float | None = None
    positions: dict[str, float] = Field(default_factory=dict)
    rounds: dict[str, float] = Field(default_factory=dict)


class SimulationDetailResponse(BaseModel):
    meta: SimulationSummary
    rows: list[SimulationRow]
    round_columns: list[str] = Field(default_factory=list)
    position_count: int = 0

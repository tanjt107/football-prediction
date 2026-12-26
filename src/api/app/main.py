from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from functools import lru_cache
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware

from .config import get_settings
from .schemas import (
    HealthResponse,
    MetaResponse,
    ResultMatch,
    ScheduleMatch,
    SimulationDetailResponse,
    SimulationSummary,
    TeamRatingRow,
)

settings = get_settings()
app = FastAPI(title="Football Prediction Analytics API", version="2.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origin_list,
    allow_credentials=False,
    allow_methods=["GET", "OPTIONS"],
    allow_headers=["*"],
)


@lru_cache(maxsize=1)
def get_repo():
    if settings.mock_data:
        from .mock_data import MockRepository

        return MockRepository()

    from .bigquery_repo import BigQueryRepository

    return BigQueryRepository(settings.gcp_project, settings.cache_ttl_seconds)


def _match_text(query: str | None, *fields: str | None) -> bool:
    if not query:
        return True
    q = query.lower()
    return any(f and q in f.lower() for f in fields)


@app.get("/api/health", response_model=HealthResponse)
def health() -> HealthResponse:
    return HealthResponse(
        status="ok",
        data_source="mock" if settings.mock_data else "bigquery",
        cache_ttl_seconds=settings.cache_ttl_seconds,
    )


@app.get("/api/meta", response_model=MetaResponse)
def meta() -> MetaResponse:
    return get_repo().get_meta()


@app.get("/api/schedule", response_model=list[ScheduleMatch])
def schedule(
    league: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[ScheduleMatch]:
    return [
        m
        for m in get_repo().get_schedule()
        if _match_text(league, m.league_name_en, m.league_name)
        and _match_text(search, m.home_name_en, m.away_name_en, m.home_name, m.away_name)
    ]


HKT = timezone(timedelta(hours=8))


@app.get("/api/results", response_model=list[ResultMatch])
def results(
    start_date: date | None = Query(default=None),
    end_date: date | None = Query(default=None),
    league: str | None = Query(default=None),
    search: str | None = Query(default=None),
    limit: int = Query(default=200, ge=1, le=500),
) -> list[ResultMatch]:
    end = end_date or datetime.now(HKT).date()
    start = start_date or (end - timedelta(days=6))
    rows = [
        m
        for m in get_repo().get_results(start.isoformat(), end.isoformat())
        if _match_text(league, m.league_name_en, m.league_name)
        and _match_text(search, m.home_name_en, m.away_name_en, m.home_name, m.away_name)
    ]
    return rows[:limit]


@app.get("/api/ratings", response_model=list[TeamRatingRow])
def ratings(
    type: Literal["Club", "International"] = Query(default="Club"),
    league: str | None = Query(default=None),
    search: str | None = Query(default=None),
) -> list[TeamRatingRow]:
    return [
        t
        for t in get_repo().get_ratings(type)
        if _match_text(league, t.league_name_en, t.league_name)
        and _match_text(search, t.name_en, t.name)
    ]


@app.get("/api/simulations", response_model=list[SimulationSummary])
def simulations() -> list[SimulationSummary]:
    return get_repo().list_simulations()


@app.get("/api/simulations/{league_key:path}", response_model=SimulationDetailResponse)
def simulation_detail(league_key: str) -> SimulationDetailResponse:
    detail = get_repo().get_simulation(league_key)
    if not detail:
        raise HTTPException(status_code=404, detail="Simulation not found")
    return detail

from __future__ import annotations

from pathlib import Path
import threading
from typing import Any

from cachetools import TTLCache
from google.cloud import bigquery

from .schemas import (
    MetaResponse,
    ResultMatch,
    ScheduleMatch,
    SimulationDetailResponse,
    SimulationRow,
    SimulationSummary,
    TeamRatingRow,
)

SQL_DIR = Path(__file__).parent / "sql"


class BigQueryRepository:
    def __init__(self, project_id: str, cache_ttl_seconds: int = 1200) -> None:
        self.project_id = project_id
        self.client = bigquery.Client(project=project_id)
        self._cache: TTLCache = TTLCache(maxsize=128, ttl=cache_ttl_seconds)
        self._lock = threading.RLock()

    def _cached(self, key: str, loader):
        with self._lock:
            if key in self._cache:
                return self._cache[key]
        value = loader()
        with self._lock:
            self._cache[key] = value
        return value

    def _query(
        self, filename: str, params: dict[str, tuple[str, Any]] | None = None
    ) -> list[dict[str, Any]]:
        sql = (SQL_DIR / filename).read_text(encoding="utf-8").format(project_id=self.project_id)
        cfg = (
            bigquery.QueryJobConfig(
                query_parameters=[
                    bigquery.ScalarQueryParameter(k, t, v) for k, (t, v) in params.items()
                ]
            )
            if params
            else None
        )
        return [dict(r) for r in self.client.query(sql, job_config=cfg).result()]

    def get_meta(self) -> MetaResponse:
        def _load() -> MetaResponse:
            rows = self._query("meta.sql")
            return MetaResponse(
                data_source="bigquery",
                last_updated=rows[0]["last_updated"] if rows else None,
                simulations=self.list_simulations(),
            )

        return self._cached("meta", _load)

    def get_schedule(self) -> list[ScheduleMatch]:
        return self._cached(
            "schedule",
            lambda: [ScheduleMatch(**r) for r in self._query("schedule.sql")],
        )

    def get_results(self, days: int = 14) -> list[ResultMatch]:
        return self._cached(
            f"results:{days}",
            lambda: [
                ResultMatch(**r) for r in self._query("results.sql", {"days": ("INT64", days)})
            ],
        )

    def get_ratings(self, team_type: str = "Club") -> list[TeamRatingRow]:
        return self._cached(
            f"ratings:{team_type}",
            lambda: [
                TeamRatingRow(**r)
                for r in self._query("ratings.sql", {"team_type": ("STRING", team_type)})
            ],
        )

    def list_simulations(self) -> list[SimulationSummary]:
        return self._cached(
            "simulations:list",
            lambda: [SimulationSummary(**r) for r in self._query("simulations_list.sql")],
        )

    def get_simulation(self, league_key: str) -> SimulationDetailResponse | None:
        meta = next((s for s in self.list_simulations() if s.league_key == league_key), None)
        if not meta:
            return None

        def _load() -> SimulationDetailResponse:
            rows, round_cols, max_pos = [], [], 0
            for r in self._query("simulation_detail.sql", {"league_key": ("STRING", league_key)}):
                tbl = r.get("table") or {}
                positions = {
                    k: round(float(v), 4)
                    for k, v in (r.get("positions") or {}).items()
                    if v and float(v) > 0
                }
                rounds = {
                    k: round(float(v), 4)
                    for k, v in (r.get("rounds") or {}).items()
                    if v and float(v) > 0
                }
                max_pos = max(
                    [max_pos] + [int(k[1:]) for k in positions if k.startswith("_") and k[1:].isdigit()]
                )
                round_cols.extend(k for k in rounds if k not in round_cols)
                rows.append(
                    SimulationRow(
                        team_id=r.get("team_id"),
                        name=r["name"],
                        name_en=r["name_en"],
                        transfermarkt_id=r.get("transfermarkt_id"),
                        group=r.get("group_name"),
                        rating=r.get("rating"),
                        offence=r.get("offence"),
                        defence=r.get("defence"),
                        projected_points=round(
                            float(tbl.get("wins") or 0) * 3
                            + float(tbl.get("draws") or 0)
                            + float(tbl.get("correction") or 0),
                            1,
                        ),
                        projected_gd=round(
                            float(tbl.get("scored") or 0) - float(tbl.get("conceded") or 0), 1
                        ),
                        positions=positions,
                        rounds=rounds,
                    )
                )

            rows.sort(
                key=lambda x: (
                    x.group or "",
                    -(x.rounds.get("winner") or x.positions.get("_1") or 0.0),
                    -(x.projected_points or 0.0),
                    -(x.rating or 0.0),
                )
            )
            return SimulationDetailResponse(
                meta=meta, rows=rows, round_columns=round_cols, position_count=max_pos
            )

        return self._cached(f"simulations:detail:{league_key}", _load)

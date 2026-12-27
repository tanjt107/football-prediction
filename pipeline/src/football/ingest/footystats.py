from __future__ import annotations

from datetime import datetime, timezone
import logging
from typing import Any

import httpx

from football.db import Database

BASE_URL = "https://api.football-data-api.com"


def _get(client: httpx.Client, endpoint: str, params: dict[str, Any]) -> Any:
    res = client.get(f"{BASE_URL}/{endpoint}", params=params, timeout=30.0)
    res.raise_for_status()
    return res.json().get("data", [])


def normalize_match(raw: dict[str, Any], league_id: int, season_id: int, season_year: str) -> tuple[Any, ...]:
    done = raw.get("status") == "complete"
    h_xg, a_xg = float(raw.get("team_a_xg") or 0), float(raw.get("team_b_xg") or 0)
    timings_ok = raw.get("goal_timings_recorded") == 1
    return (
        int(raw["id"]),
        season_id,
        season_year,
        league_id,
        datetime.fromtimestamp(int(raw["date_unix"]), tz=timezone.utc),
        str(raw.get("status", "incomplete")),
        int(raw["homeID"]),
        int(raw["awayID"]),
        bool(raw.get("no_home_away")),
        raw.get("homeGoalCount") if done else None,
        raw.get("awayGoalCount") if done else None,
        raw.get("homeGoals") if timings_ok else None,
        raw.get("awayGoals") if timings_ok else None,
        h_xg if h_xg > 0 else None,
        a_xg if a_xg > 0 else None,
    )


def ingest_footystats(db: Database, api_key: str, recent_seasons: int = 2) -> None:
    if not api_key:
        raise ValueError("FOOTYSTATS_API_KEY is required")

    with httpx.Client() as client:
        leagues = _get(client, "league-list", {"key": api_key, "chosen_leagues_only": "true"})
        logging.info("FootyStats: %d chosen leagues", len(leagues))

        for lg in leagues:
            seasons = sorted(lg.get("season", []), key=lambda s: int(s["id"]))[-recent_seasons:]
            if not seasons:
                continue
            latest_id = int(seasons[-1]["id"])
            name, country = str(lg["name"]), str(lg["country"])
            raw_meta = _get(client, "league-season", {"key": api_key, "season_id": latest_id})
            meta = raw_meta if isinstance(raw_meta, dict) else (raw_meta[0] if raw_meta else {})
            div_num = int(meta.get("division") or 1)
            fmt = str(meta.get("format") or "Domestic League")
            is_league = fmt == "Domestic League" and div_num > 0
            division = f"{country}{div_num}" if div_num > 1 else country

            latest_teams = _get(client, "league-teams", {"key": api_key, "season_id": latest_id})
            ltype = "International" if country == "International" and any("National Team" in str(t.get("name", "")) for t in latest_teams) else "Club"

            row = db.fetch_one(
                """
                insert into public.leagues
                  (id, footystats_name, country, type, division, format, is_league, name_en, latest_season_id, season_year, season_status)
                values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                on conflict (footystats_name) do update set
                  division = excluded.division, format = excluded.format, is_league = excluded.is_league,
                  latest_season_id = excluded.latest_season_id, season_year = excluded.season_year, season_status = excluded.season_status
                returning id
                """,
                (latest_id, name, country, ltype, division, fmt, is_league, name, latest_id, str(seasons[-1].get("year", "")), str(meta.get("status") or "In Progress")),
            )
            db_league_id = int(row["id"])

            for s in seasons:
                sid, s_year = int(s["id"]), str(s.get("year", ""))
                teams = latest_teams if sid == latest_id else _get(client, "league-teams", {"key": api_key, "season_id": sid})
                db.executemany(
                    """
                    insert into public.teams (id, solver_id, type, country, league_id, name_en)
                    values (%s,%s,%s,%s,%s,%s)
                    on conflict (id) do update set
                      league_id = coalesce(excluded.league_id, public.teams.league_id), name_en = excluded.name_en
                    """,
                    [
                        (
                            int(t["id"]), str(t.get("country") if ltype == "International" else t["id"]),
                            ltype, str(t.get("country") or country), db_league_id if is_league else None,
                            str(t.get("cleanName") or t.get("english_name") or t["name"]),
                        )
                        for t in teams
                    ],
                )
                matches = _get(client, "league-matches", {"key": api_key, "season_id": sid})
                db.executemany(
                    """
                    insert into public.matches
                      (id, season_id, season_year, league_id, kickoff_at, status, home_team_id, away_team_id,
                       is_neutral, home_goals, away_goals, home_goal_timings, away_goal_timings, home_xg, away_xg)
                    values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    on conflict (id) do update set
                      kickoff_at = excluded.kickoff_at, status = excluded.status, is_neutral = excluded.is_neutral,
                      home_goals = excluded.home_goals, away_goals = excluded.away_goals,
                      home_goal_timings = excluded.home_goal_timings, away_goal_timings = excluded.away_goal_timings,
                      home_xg = excluded.home_xg, away_xg = excluded.away_xg
                    """,
                    [normalize_match(m, db_league_id, sid, s_year) for m in matches if m.get("homeID") and m.get("awayID")],
                )

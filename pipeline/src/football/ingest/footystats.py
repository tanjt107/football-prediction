from __future__ import annotations

from datetime import datetime, timezone
import logging
import re
from typing import Any

import httpx

from football.db import Database
from football.ingest import request_json

BASE_URL = "https://api.football-data-api.com"
_YEAR_RE = re.compile(r"(20\d{2})")
_QUALIFIER_RE = re.compile(r"\bqualif", re.IGNORECASE)

# FootyStats sets `no_home_away=1` on almost all cups, internationals, and league playoff rounds
# even when played at home stadiums. Only single-host finals tournaments & neutral-site super cups
# should disable home advantage.
_NEUTRAL_EXACT = frozenset({
    "International World Cup",
    "International FIFA World Cup 2022 Qatar",
    "International UEFA Euro Championship",
    "International Copa America",
    "International Africa Cup of Nations",
    "International AFC Asian Cup",
    "International CONCACAF Gold Cup",
    "International Gulf Cup of Nations",
    "International EAFF E1 Football Championship",
    "International WC Qualification Intercontinental Playoffs",
    "International FIFA Club World Cup",
    "Europe UEFA Super Cup",
    "England Community Shield",
    "Spain Supercopa de Espana",
    "Italy Supercoppa Italiana",
    "France Trophee des Champions - Super Cup",
    "Portugal Portuguese Super Cup",
    "Argentina Supercopa Argentina",
    "Japan Super Cup",
    "Saudi Arabia Super Cup",
    "Chile Super Cup",
    "China Super Cup",
    "Mexico Campeón de Campeones",
})
_NEUTRAL_SUBSTRINGS = (
    "world cup",
    "euro championship",
    "copa america",
    "africa cup of nations",
    "asian cup",
    "gold cup",
    "gulf cup",
    "eaff e1",
    "intercontinental playoffs",
    "club world cup",
)


def is_neutral_competition(league_name: str | None) -> bool:
    if not league_name:
        return False
    if league_name in _NEUTRAL_EXACT:
        return True
    low = league_name.lower()
    if _QUALIFIER_RE.search(low):
        return False
    return any(s in low for s in _NEUTRAL_SUBSTRINGS)


def _get(client: httpx.Client, endpoint: str, params: dict[str, Any]) -> Any:
    page, rows = 1, []
    while True:
        body = request_json("GET", f"{BASE_URL}/{endpoint}", client=client, params={**params, "page": page}, attempts=4)
        data = body.get("data", [])
        if not isinstance(data, list):
            return data
        rows.extend(data)
        pager = body.get("pager") or {}
        if int(pager.get("current_page") or 1) >= int(pager.get("max_page") or 1):
            return rows
        page += 1


def _season_end_year(raw: str | None) -> int:
    years = _YEAR_RE.findall(raw or "")
    return int(years[-1]) if years else 0


def select_seasons_to_sync(
    seasons: list[dict[str, Any]],
    known_seasons: set[int],
    stale_seasons: set[int],
    min_year: int,
    is_active_latest: bool,
    full_sync: bool,
) -> tuple[int | None, list[dict[str, Any]]]:
    eligible = [s for s in sorted(seasons, key=lambda x: int(x["id"])) if _season_end_year(str(s.get("year", ""))) >= min_year]
    if not eligible:
        return None, []
    latest_id = int(eligible[-1]["id"])
    to_fetch = [
        s for s in eligible
        if int(s["id"]) not in known_seasons
        or int(s["id"]) in stale_seasons
        or (full_sync and int(s["id"]) == latest_id and is_active_latest)
    ]
    return latest_id, to_fetch


def normalize_match(
    raw: dict[str, Any],
    league_id: int,
    season_id: int,
    season_year: str,
    is_neutral_league: bool = False,
) -> tuple[Any, ...]:
    done = raw.get("status") == "complete"
    h_xg, a_xg = float(raw.get("team_a_xg") or 0), float(raw.get("team_b_xg") or 0)
    timings_ok = raw.get("goal_timings_recorded") == 1
    rid = raw.get("roundID")
    return (
        int(raw["id"]),
        season_id,
        season_year,
        league_id,
        int(rid) if rid else None,
        datetime.fromtimestamp(int(raw["date_unix"]), tz=timezone.utc),
        str(raw.get("status", "incomplete")),
        int(raw["homeID"]),
        int(raw["awayID"]),
        bool(is_neutral_league),
        raw.get("homeGoalCount") if done else None,
        raw.get("awayGoalCount") if done else None,
        raw.get("homeGoals") if timings_ok else None,
        raw.get("awayGoals") if timings_ok else None,
        h_xg if h_xg > 0 else None,
        a_xg if a_xg > 0 else None,
    )


def _fetch_stage_tables(client: httpx.Client, api_key: str, season_id: int) -> list[dict[str, Any]]:
    data = _get(client, "league-tables", {"key": api_key, "season_id": season_id})
    specs = data.get("specific_tables") if isinstance(data, dict) else []
    out = []
    for sp in specs or []:
        teams = [int(r["id"]) for r in (sp.get("table") or []) if r.get("id")]
        groups = [
            {"name": str(g.get("name") or ""), "teams": [int(r["id"]) for r in (g.get("table") or []) if r.get("id")]}
            for g in (sp.get("groups") or [])
        ]
        if sp.get("round_id"):
            out.append({"round_id": int(sp["round_id"]), "round": str(sp.get("round") or ""), "teams": teams, "groups": groups})
    return out


def ingest_footystats(db: Database, api_key: str, years_back: int = 5, full_sync: bool = False) -> int:
    if not api_key:
        raise ValueError("FOOTYSTATS_API_KEY is required")

    known_leagues = {
        r["footystats_name"]: (r["season_status"], r["latest_season_id"])
        for r in db.fetch_all("select footystats_name, season_status, latest_season_id from public.leagues")
    }
    known_seasons = {int(r["season_id"]) for r in db.fetch_all("select distinct season_id from public.matches")}
    stale_seasons = {
        int(r["season_id"])
        for r in db.fetch_all(
            """
            select distinct season_id from public.matches
            where kickoff_at >= now() - interval '3 days'
              and ((status = 'incomplete' and kickoff_at <= now()) or (status = 'complete' and home_xg is null))
            """
        )
    }
    min_year = datetime.now(timezone.utc).year - years_back
    synced = 0

    with httpx.Client() as client:
        leagues = _get(client, "league-list", {"key": api_key, "chosen_leagues_only": "true"})
        logging.info("FootyStats: %d chosen leagues (full_sync=%s, stale=%d)", len(leagues), full_sync, len(stale_seasons))

        for lg in leagues:
            name, country = str(lg["name"]), str(lg["country"])
            existing = known_leagues.get(name)
            seasons_raw = lg.get("season", [])
            eligible_latest = max((int(s["id"]) for s in seasons_raw), default=None)
            is_active = existing is None or existing[0] != "Completed" or existing[1] != eligible_latest
            latest_id, to_fetch = select_seasons_to_sync(seasons_raw, known_seasons, stale_seasons, min_year, is_active, full_sync)
            if latest_id is None or (not to_fetch and existing is not None):
                continue

            raw_meta = _get(client, "league-season", {"key": api_key, "season_id": latest_id})
            meta = raw_meta if isinstance(raw_meta, dict) else (raw_meta[0] if raw_meta else {})
            div_num = int(meta.get("division") or 1)
            fmt = str(meta.get("format") or "Domestic League")
            is_league = fmt == "Domestic League" and div_num > 0
            division = f"{country}{div_num}" if div_num > 1 else country

            latest_teams = _get(client, "league-teams", {"key": api_key, "season_id": latest_id})
            ltype = "International" if country == "International" and any("National Team" in str(t.get("name", "")) for t in latest_teams) else "Club"
            latest_year = next((str(s.get("year", "")) for s in seasons_raw if int(s["id"]) == latest_id), "")
            stages = _fetch_stage_tables(client, api_key, latest_id) if not is_league else None

            row = db.fetch_one(
                """
                insert into public.leagues
                  (id, footystats_name, country, type, division, format, is_league, name_en, latest_season_id, season_year, season_status, stage_tables)
                values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                on conflict (footystats_name) do update set
                  division = excluded.division, format = excluded.format, is_league = excluded.is_league,
                  latest_season_id = excluded.latest_season_id, season_year = excluded.season_year,
                  season_status = excluded.season_status, stage_tables = coalesce(excluded.stage_tables, public.leagues.stage_tables)
                returning id
                """,
                (latest_id, name, country, ltype, division, fmt, is_league, name, latest_id, latest_year, str(meta.get("status") or "In Progress"), stages),
            )
            db_league_id = int(row["id"])

            for s in to_fetch:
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
                            int(t["id"]),
                            str(t["country"]) if ltype == "International" and t.get("country") and ("national team" in str(t.get("name", "")).lower() or str(t.get("cleanName") or "").lower() == str(t["country"]).lower()) else str(t["id"]),
                            ltype, str(t.get("country") or country), db_league_id if is_league else None,
                            str(t.get("cleanName") or t.get("english_name") or t["name"]),
                        )
                        for t in teams
                    ],
                )
                matches = [
                    m for m in _get(client, "league-matches", {"key": api_key, "season_id": sid})
                    if int(m.get("homeID") or 0) > 0 and int(m.get("awayID") or 0) > 0 and int(m.get("date_unix") or 0) > 0
                ]
                seen_ids = {int(t["id"]) for t in teams}
                extra_teams = {
                    tid: str(m.get(nk) or f"Team {tid}")
                    for m in matches
                    for ik, nk in (("homeID", "home_name"), ("awayID", "away_name"))
                    if (tid := int(m[ik])) not in seen_ids
                }
                if extra_teams:
                    db.executemany(
                        "insert into public.teams (id, solver_id, type, country, league_id, name_en) values (%s,%s,%s,%s,%s,%s) on conflict (id) do nothing",
                        [(tid, str(nm if ltype == "International" else tid), ltype, country, None, nm) for tid, nm in extra_teams.items()],
                    )
                db.executemany(
                    """
                    insert into public.matches
                      (id, season_id, season_year, league_id, round_id, kickoff_at, status, home_team_id, away_team_id,
                       is_neutral, home_goals, away_goals, home_goal_timings, away_goal_timings, home_xg, away_xg)
                    values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)
                    on conflict (id) do update set
                      round_id = coalesce(excluded.round_id, public.matches.round_id),
                      kickoff_at = excluded.kickoff_at, status = excluded.status, is_neutral = excluded.is_neutral,
                      home_goals = excluded.home_goals, away_goals = excluded.away_goals,
                      home_goal_timings = excluded.home_goal_timings, away_goal_timings = excluded.away_goal_timings,
                      home_xg = excluded.home_xg, away_xg = excluded.away_xg
                    """,
                    [normalize_match(m, db_league_id, sid, s_year, is_neutral_competition(name)) for m in matches],
                )
                synced += 1
    logging.info("FootyStats synced %d seasons", synced)
    return synced

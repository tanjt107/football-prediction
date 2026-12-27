from __future__ import annotations

import logging
import time
from typing import Any

import httpx

from football.db import Database

_HEADERS = {"User-Agent": "FootballAnalysisBot/3.0 (https://github.com/football-prediction; contact@football-analysis)"}


def _wd_get(client: httpx.Client, params: dict[str, Any], state: dict[str, bool]) -> dict[str, Any] | None:
    if state["throttled"]:
        return None
    time.sleep(0.35)
    res = client.get("https://www.wikidata.org/w/api.php", params={**params, "format": "json"})
    if res.status_code == 429:
        state["throttled"] = True
        return None
    return res.json() if res.is_success else None


def lookup_wikidata(client: httpx.Client, name: str, is_league: bool, state: dict[str, bool]) -> tuple[str | None, str | None]:
    prop = "P7441" if is_league else "P7223"
    try:
        r1 = _wd_get(client, {"action": "wbsearchentities", "search": name, "language": "en", "limit": 3}, state)
        qids = [h["id"] for h in ((r1 or {}).get("search") or [])]
        r2 = _wd_get(client, {"action": "wbgetentities", "ids": "|".join(qids), "props": "claims|labels", "languages": "zh-hk|zh-hant|zh-tw"}, state) if qids else None
        for qid in qids:
            ent = ((r2 or {}).get("entities") or {}).get(qid) or {}
            claims = ent.get("claims", {}).get(prop) or []
            if claims and (val := claims[0].get("mainsnak", {}).get("datavalue", {}).get("value")):
                labels = ent.get("labels", {})
                zh = next((labels[k]["value"] for k in ("zh-hk", "zh-hant", "zh-tw") if k in labels), None)
                return str(val), zh
    except Exception:
        return None, None
    return None, None


def enrich_from_wikidata(db: Database, limit: int = 40) -> tuple[int, int]:
    db.execute(
        """
        update public.leagues l set name_zh = o.tournament_name_zh
        from (select distinct hkjc_tournament_id, tournament_name_zh from public.hkjc_odds where hkjc_tournament_id is not null and tournament_name_zh is not null) o
        where l.hkjc_id = o.hkjc_tournament_id and (l.name_zh is null or l.name_zh <> o.tournament_name_zh)
        """
    )
    state = {"throttled": False}
    lg_done, tm_done = 0, 0
    with httpx.Client(headers=_HEADERS, timeout=8.0) as wd:
        leagues = db.fetch_all(
            "select id, footystats_name from public.leagues where ai_verified_at is null and (transfermarkt_id is null or name_zh is null) order by display_order, id limit %s",
            (limit,),
        )
        lg_rows = []
        for lg in leagues:
            if state["throttled"]:
                break
            tm_id, zh = lookup_wikidata(wd, lg["footystats_name"], True, state)
            lg_rows.append((tm_id, zh, int(lg["id"])))
        if lg_rows:
            db.executemany(
                "update public.leagues set transfermarkt_id = coalesce(transfermarkt_id, %s), name_zh = coalesce(name_zh, %s), ai_verified_at = now() where id = %s",
                lg_rows,
            )
            lg_done = len(lg_rows)

        teams = db.fetch_all(
            """
            select t.id, t.name_en from public.teams t left join public.leagues l on l.id = t.league_id
            where t.ai_verified_at is null and (t.transfermarkt_id is null or t.name_zh is null)
            order by exists (select 1 from public.matches m where m.status = 'incomplete' and t.id in (m.home_team_id, m.away_team_id)) desc,
                     coalesce(l.display_order, 99) asc, t.id asc
            limit %s
            """,
            (limit,),
        )
        tm_rows = []
        for t in teams:
            if state["throttled"]:
                break
            tm_id, zh = lookup_wikidata(wd, t["name_en"], False, state)
            tm_int = int(tm_id) if tm_id and tm_id.isdigit() else None
            tm_rows.append((tm_int, zh, int(t["id"])))
        if tm_rows:
            db.executemany(
                "update public.teams set transfermarkt_id = coalesce(transfermarkt_id, %s), name_zh = coalesce(name_zh, %s), ai_verified_at = now() where id = %s",
                tm_rows,
            )
            tm_done = len(tm_rows)

    logging.info("Wikidata enriched: %d leagues, %d teams (throttled=%s)", lg_done, tm_done, state["throttled"])
    return lg_done, tm_done

from __future__ import annotations

from difflib import SequenceMatcher
import logging
import re
import time
from typing import Any

import httpx

from football.db import Database

_HEADERS = {"User-Agent": "FootballAnalysisBot/3.0 (https://github.com/football-prediction; contact@football-analysis)"}
_ZH_SUFFIX_RE = re.compile(r"(男子|女子)?(國家)?(足球代表隊|足球代表队|足球隊|足球队|足球會|足球会|足球俱樂部|足球俱乐部|體育會|体育会|體育俱樂部|体育俱乐部|俱樂部|俱乐部)$")


def _clean_zh(raw: str | None) -> str | None:
    if not raw:
        return None
    s = raw.strip()
    try:
        import zhconv
        s = zhconv.convert(s, "zh-hk")
    except ImportError:
        pass
    cleaned = _ZH_SUFFIX_RE.sub("", s).strip()
    return cleaned or s


def _wd_get(client: httpx.Client, params: dict[str, Any], state: dict[str, bool]) -> dict[str, Any] | None:
    if state["throttled"]:
        return None
    time.sleep(0.35)
    res = client.get("https://www.wikidata.org/w/api.php", params={**params, "format": "json"})
    if res.status_code == 429:
        state["throttled"] = True
        return None
    return res.json() if res.is_success else None


def lookup_wikidata(
    client: httpx.Client,
    name: str,
    country: str,
    kind: str,
    state: dict[str, bool],
    known_tm_id: str | None = None,
) -> tuple[str | None, str | None] | None:
    prop = "P7441" if kind == "League" else "P7223"
    if kind == "International":
        query = f"{name} national football team"
    elif kind == "League":
        query = f"{name} football"
    else:
        query = f"{name} {country} football" if country and country.lower() not in name.lower() else f"{name} football"

    try:
        r1 = _wd_get(client, {"action": "query", "list": "search", "srsearch": query, "srlimit": 5}, state)
        if state["throttled"] or r1 is None:
            return None
        qids = [h["title"] for h in ((r1.get("query") or {}).get("search") or [])]
        if not qids:
            return None, None
        r2 = _wd_get(
            client,
            {"action": "wbgetentities", "ids": "|".join(qids), "props": "claims|labels", "languages": "en|zh-hk|zh-hant|zh-tw|zh"},
            state,
        )
        if state["throttled"] or r2 is None:
            return None
        for qid in qids:
            ent = (r2.get("entities") or {}).get(qid) or {}
            claims = ent.get("claims", {}).get(prop) or []
            if not claims or not (val := claims[0].get("mainsnak", {}).get("datavalue", {}).get("value")):
                continue
            tm_val = str(val)
            labels = ent.get("labels", {})
            en_lbl = (labels.get("en") or {}).get("value", "")
            if known_tm_id:
                if tm_val != str(known_tm_id):
                    continue
            elif SequenceMatcher(None, name.lower(), en_lbl.lower()).ratio() < 0.45 and name.lower() not in en_lbl.lower():
                continue
            zh_raw = next((labels[k]["value"] for k in ("zh-hk", "zh-hant", "zh-tw", "zh") if k in labels), None)
            return tm_val, (zh_raw if kind == "League" else _clean_zh(zh_raw))
    except Exception:
        return None
    return None, None


def enrich_from_wikidata(db: Database, limit: int = 50) -> tuple[int, int]:
    # Normalize any previously stored Simplified Chinese / "足球俱樂部" suffixes on non-HKJC teams
    dirty = db.fetch_all("select id, name_zh from public.teams where hkjc_id is null and name_zh is not null")
    cleaned_updates = [
        (c, int(r["id"]))
        for r in dirty
        if (c := _clean_zh(r["name_zh"])) and c != r["name_zh"]
    ]
    if cleaned_updates:
        db.executemany("update public.teams set name_zh = %s where id = %s", cleaned_updates)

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
            """
            select l.id, l.footystats_name, l.country, l.transfermarkt_id from public.leagues l
            where (l.transfermarkt_id is null or l.name_zh is null)
              and (l.ai_verified_at is null or exists (select 1 from public.hkjc_odds o where o.league_id = l.id))
            order by exists (select 1 from public.hkjc_odds o where o.league_id = l.id) desc,
                     (l.country in ('Hong Kong', 'China')) desc, l.display_order, l.id
            limit %s
            """,
            (limit,),
        )
        lg_rows = []
        for lg in leagues:
            if state["throttled"]:
                break
            hit = lookup_wikidata(wd, lg["footystats_name"], lg["country"] or "", "League", state, lg["transfermarkt_id"])
            if hit is not None:
                lg_rows.append((hit[0], hit[1], int(lg["id"])))
        if lg_rows:
            db.executemany(
                "update public.leagues set transfermarkt_id = coalesce(transfermarkt_id, %s), name_zh = coalesce(name_zh, %s), ai_verified_at = now() where id = %s",
                lg_rows,
            )
            lg_done = len(lg_rows)

        teams = db.fetch_all(
            """
            select t.id, t.name_en, t.country, t.type, t.transfermarkt_id from public.teams t left join public.leagues l on l.id = t.league_id
            where (t.transfermarkt_id is null or t.name_zh is null)
              and (t.ai_verified_at is null or exists (select 1 from public.hkjc_odds o where t.id in (o.home_team_id, o.away_team_id)))
            order by exists (select 1 from public.hkjc_odds o where t.id in (o.home_team_id, o.away_team_id)) desc,
                     t.in_team_rating desc,
                     (t.country in ('Hong Kong', 'China', 'Macau')) desc,
                     (t.type = 'International') desc,
                     exists (select 1 from public.matches m where m.status = 'incomplete' and t.id in (m.home_team_id, m.away_team_id)) desc,
                     coalesce(l.display_order, 99) asc, t.id asc
            limit %s
            """,
            (limit,),
        )
        tm_rows = []
        for t in teams:
            if state["throttled"]:
                break
            known = str(t["transfermarkt_id"]) if t["transfermarkt_id"] else None
            hit = lookup_wikidata(wd, t["name_en"], t["country"] or "", t["type"], state, known)
            if hit is not None:
                tm_int = int(hit[0]) if hit[0] and hit[0].isdigit() else None
                tm_rows.append((tm_int, hit[1], int(t["id"])))
        if tm_rows:
            db.executemany(
                "update public.teams set transfermarkt_id = coalesce(transfermarkt_id, %s), name_zh = coalesce(name_zh, %s), ai_verified_at = now() where id = %s",
                tm_rows,
            )
            tm_done = len(tm_rows)

    logging.info("Wikidata enriched: %d leagues, %d teams (throttled=%s)", lg_done, tm_done, state["throttled"])
    return lg_done, tm_done

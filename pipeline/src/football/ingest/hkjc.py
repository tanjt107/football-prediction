from __future__ import annotations

from datetime import datetime
import logging
from typing import Any

import httpx

from football.db import Database

HKJC_URL = "https://info.cld.hkjc.com/graphql/base/"

_MATCHES_QUERY = """
      query matchList($startIndex: Int, $endIndex: Int,$startDate: String, $endDate: String, $matchIds: [String], $tournIds: [String], $fbOddsTypes: [FBOddsType]!, $fbOddsTypesM: [FBOddsType]!, $inplayOnly: Boolean, $featuredMatchesOnly: Boolean, $frontEndIds: [String], $earlySettlementOnly: Boolean, $showAllMatch: Boolean) {
        matches(startIndex: $startIndex,endIndex: $endIndex, startDate: $startDate, endDate: $endDate, matchIds: $matchIds, tournIds: $tournIds, fbOddsTypes: $fbOddsTypesM, inplayOnly: $inplayOnly, featuredMatchesOnly: $featuredMatchesOnly, frontEndIds: $frontEndIds, earlySettlementOnly: $earlySettlementOnly, showAllMatch: $showAllMatch) {
          id
          frontEndId
          matchDate
          kickOffTime
          status
          updateAt
          sequence
          esIndicatorEnabled
          homeTeam {
            id
            name_en
            name_ch
          }
          awayTeam {
            id
            name_en
            name_ch
          }
          tournament {
            id
            frontEndId
            nameProfileId
            isInteractiveServiceAvailable
            code
            name_en
            name_ch
          }
          isInteractiveServiceAvailable
          inplayDelay
          venue {
            code
            name_en
            name_ch
          }
          tvChannels {
            code
            name_en
            name_ch
          }
          liveEvents {
            id
            code
          }
          featureStartTime
          featureMatchSequence
          poolInfo {
            normalPools
            inplayPools
            sellingPools
            ntsInfo
            entInfo
          }
          runningResult {
            homeScore
            awayScore
            corner
          }
          runningResultExtra {
            homeScore
            awayScore
            corner
          }
          adminOperation {
            remark {
              typ
            }
          }
          foPools(fbOddsTypes: $fbOddsTypes) {
            id
            status
            oddsType
            instNo
            inplay
            name_ch
            name_en
            updateAt
            expectedSuspendDateTime
            lines {
              lineId
              status
              condition
              main
              combinations {
                combId
                str
                status
                offerEarlySettlement
                currentOdds
                selections {
                  selId
                  str
                  name_ch
                  name_en
                }
              }
            }
          }
        }
      }
      """

_TEAM_LIST_QUERY = """query teamList {
  teamList {
    id
    code
    name_ch
    name_en
  }
}"""


def _post_gql(proxy_url: str, payload: dict[str, Any]) -> dict[str, Any]:
    res = httpx.post(proxy_url.strip() or HKJC_URL, headers={"content-type": "application/json"}, json=payload, timeout=15.0)
    res.raise_for_status()
    body = res.json()
    if body.get("errors"):
        logging.warning("HKJC GraphQL errors: %s", body["errors"])
    return body.get("data") or {}


def parse_hkjc_match(raw: dict[str, Any]) -> dict[str, Any]:
    had, hdc, hdc_line = {}, {}, None
    for pool in raw.get("foPools") or []:
        otype = pool.get("oddsType")
        for line in pool.get("lines") or []:
            combos = {str(c["str"]): float(c["currentOdds"]) for c in (line.get("combinations") or []) if c.get("currentOdds")}
            if otype == "HAD":
                had.update(combos)
            elif otype == "HDC" and (line.get("main") or hdc_line is None):
                hdc_line, hdc = line.get("condition"), combos

    trn, home, away = raw.get("tournament") or {}, raw.get("homeTeam") or {}, raw.get("awayTeam") or {}
    return {
        "hkjc_match_id": str(raw["id"]),
        "kickoff_at": datetime.fromisoformat(str(raw["kickOffTime"])),
        "hkjc_tournament_id": str(trn.get("code") or trn.get("id") or ""),
        "tournament_name_en": trn.get("name_en"),
        "tournament_name_zh": trn.get("name_ch"),
        "hkjc_home_id": str(home.get("id") or ""),
        "home_name_en": home.get("name_en"),
        "home_name_zh": home.get("name_ch"),
        "hkjc_away_id": str(away.get("id") or ""),
        "away_name_en": away.get("name_en"),
        "away_name_zh": away.get("name_ch"),
        "is_neutral": ((raw.get("venue") or {}).get("code") or "").upper() == "N",
        "had_h": had.get("H"),
        "had_d": had.get("D"),
        "had_a": had.get("A"),
        "hdc_line": hdc_line,
        "hdc_h": hdc.get("H"),
        "hdc_a": hdc.get("A"),
    }


def fetch_hkjc_matches(proxy_url: str = "") -> list[dict[str, Any]]:
    data = _post_gql(proxy_url, {
        "query": _MATCHES_QUERY,
        "variables": {"fbOddsTypes": ["HAD", "HDC"], "fbOddsTypesM": ["HAD", "HDC"], "showAllMatch": True},
    })
    raw = data.get("matches") or []
    logging.info("HKJC fetched %d matches", len(raw))
    return [parse_hkjc_match(m) for m in raw]


def sync_hkjc_team_names(db: Database, proxy_url: str = "") -> int:
    teams = _post_gql(proxy_url, {"query": _TEAM_LIST_QUERY, "operationName": "teamList"}).get("teamList") or []
    if not teams:
        return 0
    by_id = {str(t["id"]): str(t["name_ch"]).strip() for t in teams if t.get("id") and t.get("name_ch")}
    by_en = {str(t["name_en"]).strip().lower(): (str(t["id"]), str(t["name_ch"]).strip()) for t in teams if t.get("id") and t.get("name_en") and t.get("name_ch")}

    db_teams = db.fetch_all("select id, hkjc_id, name_en, name_zh from public.teams")
    updates = []
    for r in db_teams:
        if r["hkjc_id"] and (zh := by_id.get(str(r["hkjc_id"]))):
            if r["name_zh"] != zh:
                updates.append((r["hkjc_id"], zh, int(r["id"])))
        elif not r["hkjc_id"] and (hit := by_en.get(str(r["name_en"]).strip().lower())):
            updates.append((hit[0], hit[1], int(r["id"])))
    if updates:
        db.executemany("update public.teams set hkjc_id = %s, name_zh = %s where id = %s", updates)
    logging.info("HKJC teamList: %d fetched, %d teams enriched", len(teams), len(updates))
    return len(updates)


def ingest_hkjc(db: Database, proxy_url: str = "") -> int:
    sync_hkjc_team_names(db, proxy_url)
    parsed = fetch_hkjc_matches(proxy_url)
    if not parsed:
        return 0

    lg_map = {r["hkjc_id"]: int(r["id"]) for r in db.fetch_all("select id, hkjc_id from public.leagues where hkjc_id is not null")}
    tm_map = {r["hkjc_id"]: int(r["id"]) for r in db.fetch_all("select id, hkjc_id from public.teams where hkjc_id is not null")}
    window_matches = db.fetch_all(
        "select id, home_team_id, away_team_id, kickoff_at from public.matches where kickoff_at between now() - interval '3 days' and now() + interval '14 days'"
    )
    by_pair: dict[tuple[int, int], list[tuple[int, datetime]]] = {}
    for w in window_matches:
        by_pair.setdefault((int(w["home_team_id"]), int(w["away_team_id"])), []).append((int(w["id"]), w["kickoff_at"]))

    rows = []
    for m in parsed:
        hid, aid = tm_map.get(m["hkjc_home_id"]), tm_map.get(m["hkjc_away_id"])
        match_id = next(
            (mid for mid, ko in by_pair.get((hid, aid), ()) if abs((ko - m["kickoff_at"]).total_seconds()) < 172800),
            None,
        ) if hid and aid else None
        rows.append((
            m["hkjc_match_id"], match_id, lg_map.get(m["hkjc_tournament_id"]), hid, aid, m["kickoff_at"],
            m["hkjc_tournament_id"], m["tournament_name_en"], m["tournament_name_zh"],
            m["hkjc_home_id"], m["home_name_en"], m["home_name_zh"],
            m["hkjc_away_id"], m["away_name_en"], m["away_name_zh"],
            m["is_neutral"], m["had_h"], m["had_d"], m["had_a"], m["hdc_line"], m["hdc_h"], m["hdc_a"],
        ))

    count = db.executemany(
        """
        insert into public.hkjc_odds
          (hkjc_match_id, match_id, league_id, home_team_id, away_team_id, kickoff_at,
           hkjc_tournament_id, tournament_name_en, tournament_name_zh,
           hkjc_home_id, home_name_en, home_name_zh, hkjc_away_id, away_name_en, away_name_zh,
           is_neutral, had_h, had_d, had_a, hdc_line, hdc_h, hdc_a, updated_at)
        values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now())
        on conflict (hkjc_match_id) do update set
          match_id = coalesce(excluded.match_id, public.hkjc_odds.match_id),
          league_id = coalesce(excluded.league_id, public.hkjc_odds.league_id),
          home_team_id = coalesce(excluded.home_team_id, public.hkjc_odds.home_team_id),
          away_team_id = coalesce(excluded.away_team_id, public.hkjc_odds.away_team_id),
          had_h = excluded.had_h, had_d = excluded.had_d, had_a = excluded.had_a,
          hdc_line = excluded.hdc_line, hdc_h = excluded.hdc_h, hdc_a = excluded.hdc_a, updated_at = now()
        """,
        rows,
    )
    logging.info("Upserted %d HKJC odds rows", count)
    return count

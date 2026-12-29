from __future__ import annotations

from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
import logging
import re
from typing import Any

import httpx

from football.db import Database
from football.ingest import request_json

HKJC_URL = "https://info.cld.hkjc.com/graphql/base/"

_WOMEN_EN_RE = re.compile(r"\b(women|women's|womens|ladies|female|girls)\b|\(w\)", re.IGNORECASE)
_WOMEN_ZH_RE = re.compile(r"女子|女足")
_YOUTH_RE = re.compile(r"\b(u-?1[6-9]|u-?2[0-3]|under[\s-]?(?:1[6-9]|2[0-3])|youth|reserves?)\b|青年|預備隊|U1[6-9]|U2[0-3]", re.IGNORECASE)


def is_women_match(*names: str | None) -> bool:
    return any(n and (_WOMEN_EN_RE.search(n) or _WOMEN_ZH_RE.search(n)) for n in names)


def _is_women_entry(m: dict[str, Any]) -> bool:
    return is_women_match(
        m.get("tournament_name_en"), m.get("tournament_name_zh"),
        m.get("home_name_en"), m.get("home_name_zh"),
        m.get("away_name_en"), m.get("away_name_zh"),
    )


def _hkjc_match_meta(raw: dict[str, Any]) -> dict[str, Any]:
    trn, home, away = raw.get("tournament") or {}, raw.get("homeTeam") or {}, raw.get("awayTeam") or {}
    return {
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
    }


def _has_youth_tag(name: str | None) -> bool:
    return bool(name and _YOUTH_RE.search(name))


# HKJC GraphQL enforces a strict server-side query whitelist (WHITELIST_ERROR if trimmed or reformatted).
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

_RESULTS_QUERY = """
    query matchResults($startDate: String, $endDate: String, $startIndex: Int,$endIndex: Int,$teamId: String) {
      timeOffset {
        fb
      }
      matchNumByDate(startDate: $startDate, endDate: $endDate, teamId: $teamId) {
        total
      }
      matches: matchResult(startDate: $startDate, endDate: $endDate, startIndex: $startIndex,endIndex: $endIndex, teamId: $teamId) {
        id
        status
        frontEndId
        matchDayOfWeek
        matchNumber
        matchDate
        kickOffTime
        sequence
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
          code
          name_en
          name_ch      
        }
        results {
          homeResult
          awayResult
          resultConfirmType
          payoutConfirmed
          stageId
          resultType
          sequence
        }
        poolInfo {
          payoutRefundPools
          refundPools
          ntsInfo
          entInfo
          definedPools
        }
      }
    }
  """


def _post_gql(proxy_url: str, payload: dict[str, Any], client: httpx.Client | None = None) -> dict[str, Any]:
    url = proxy_url.strip() or HKJC_URL
    body = request_json(
        "POST", url, client=client, json=payload,
        headers=None if client else {"content-type": "application/json"},
        attempts=3, backoff_shift=1, timeout=25.0,
    )
    if body.get("errors"):
        logging.warning("HKJC GraphQL errors: %s", body["errors"])
    return body.get("data") or {}


def parse_hkjc_match(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "hkjc_match_id": str(raw["id"]),
        **_hkjc_match_meta(raw),
    }


def fetch_hkjc_matches(proxy_url: str = "") -> list[dict[str, Any]]:
    data = _post_gql(proxy_url, {
        "query": _MATCHES_QUERY,
        "variables": {"fbOddsTypes": ["HAD"], "fbOddsTypesM": ["HAD"], "showAllMatch": True},
    })
    raw = data.get("matches") or []
    parsed = [m for r in raw if not _is_women_entry(m := parse_hkjc_match(r))]
    logging.info("HKJC fetched %d fixtures for mapping (%d kept after filtering women's)", len(raw), len(parsed))
    return parsed


def sync_hkjc_team_names(db: Database, proxy_url: str = "") -> int:
    teams = _post_gql(proxy_url, {"query": _TEAM_LIST_QUERY, "operationName": "teamList"}).get("teamList") or []
    if not teams:
        return 0
    by_id = {str(t["id"]): str(t["name_ch"]).strip() for t in teams if t.get("id") and t.get("name_ch")}
    db_teams = db.fetch_all("select id, hkjc_id, name_zh from public.teams where hkjc_id is not null")
    updates = [
        (zh, int(r["id"]))
        for r in db_teams
        if (zh := by_id.get(str(r["hkjc_id"]))) and r["name_zh"] != zh
    ]
    if updates:
        db.executemany("update public.teams set name_zh = %s where id = %s", updates)
    logging.info("HKJC teamList: %d fetched, %d confirmed teams updated", len(teams), len(updates))
    return len(updates)


def _name_sim(a: str | None, b: str | None) -> float:
    return SequenceMatcher(None, (a or "").lower().strip(), (b or "").lower().strip()).ratio()


def match_hkjc_by_schedule(
    hkjc_match: dict[str, Any],
    candidates: list[dict[str, Any]],
    known_hid: int | None,
    known_aid: int | None,
) -> dict[str, Any] | None:
    if _is_women_entry(hkjc_match):
        return None
    hkjc_hy = _has_youth_tag(hkjc_match.get("home_name_en"))
    hkjc_ay = _has_youth_tag(hkjc_match.get("away_name_en"))
    best, best_score = None, 0.0
    for c in candidates:
        if abs((c["kickoff_at"] - hkjc_match["kickoff_at"]).total_seconds()) > 10_800:
            continue
        if is_women_match(c.get("home_en"), c.get("away_en")):
            continue
        if hkjc_hy != _has_youth_tag(c.get("home_en")) or hkjc_ay != _has_youth_tag(c.get("away_en")):
            continue
        if known_hid and c["home_team_id"] == known_hid and _name_sim(hkjc_match["away_name_en"], c["away_en"]) >= 0.45:
            return c
        if known_aid and c["away_team_id"] == known_aid and _name_sim(hkjc_match["home_name_en"], c["home_en"]) >= 0.45:
            return c
        sh, sa = _name_sim(hkjc_match["home_name_en"], c["home_en"]), _name_sim(hkjc_match["away_name_en"], c["away_en"])
        if sh >= 0.55 and sa >= 0.55 and sh + sa > best_score:
            best, best_score = c, sh + sa
    return best if best_score >= 1.25 else None


def _load_match_window(db: Database, start_dt: datetime, end_dt: datetime) -> list[dict[str, Any]]:
    return db.fetch_all(
        """
        select m.id, m.league_id, m.home_team_id, m.away_team_id, m.kickoff_at, ht.name_en as home_en, at.name_en as away_en
        from public.matches m
        join public.teams ht on ht.id = m.home_team_id
        join public.teams at on at.id = m.away_team_id
        where m.kickoff_at between %s and %s
        """,
        (start_dt, end_dt),
    )


def _apply_links(db: Database, tm_updates: dict[int, tuple[str, str | None]], lg_updates: dict[int, tuple[str, str | None]]) -> None:
    if tm_updates:
        db.executemany(
            "update public.teams set hkjc_id = %s, name_zh = coalesce(%s, name_zh) where id = %s",
            [(hid, zh, tid) for tid, (hid, zh) in tm_updates.items()],
        )
    if lg_updates:
        db.executemany(
            "update public.leagues set hkjc_id = %s, name_zh = coalesce(%s, name_zh) where id = %s",
            [(code, zh, lid) for lid, (code, zh) in lg_updates.items()],
        )


def ingest_hkjc(db: Database, proxy_url: str = "") -> int:
    """Sync HKJC team/league IDs and Traditional Chinese names (mapping only; no odds stored)."""
    sync_hkjc_team_names(db, proxy_url)
    lg_rows = db.fetch_all("select id, hkjc_id, name_zh from public.leagues where hkjc_id is not null")
    lg_map = {r["hkjc_id"]: int(r["id"]) for r in lg_rows}
    lg_zh = {int(r["id"]): r["name_zh"] for r in lg_rows}
    tm_map = {r["hkjc_id"]: int(r["id"]) for r in db.fetch_all("select id, hkjc_id from public.teams where hkjc_id is not null")}
    parsed = fetch_hkjc_matches(proxy_url)
    if not parsed:
        return 0

    now = datetime.now(timezone.utc)
    window_matches = _load_match_window(db, now - timedelta(days=3), now + timedelta(days=14))
    by_pair: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for w in window_matches:
        by_pair.setdefault((int(w["home_team_id"]), int(w["away_team_id"])), []).append(w)

    tm_updates: dict[int, tuple[str, str | None]] = {}
    lg_updates: dict[int, tuple[str, str | None]] = {}
    lg_zh_updates: dict[int, str] = {}
    for m in parsed:
        hid, aid, lid = tm_map.get(m["hkjc_home_id"]), tm_map.get(m["hkjc_away_id"]), lg_map.get(m["hkjc_tournament_id"])
        if lid and m["tournament_name_zh"] and lg_zh.get(lid) != m["tournament_name_zh"]:
            lg_zh_updates[lid] = m["tournament_name_zh"]
            lg_zh[lid] = m["tournament_name_zh"]
        hit = next((w for w in by_pair.get((hid, aid), ()) if abs((w["kickoff_at"] - m["kickoff_at"]).total_seconds()) < 172800), None) if hid and aid else None
        if not hit and (hit := match_hkjc_by_schedule(m, window_matches, hid, aid)):
            if not hid and m["hkjc_home_id"]:
                hid = int(hit["home_team_id"])
                tm_map[m["hkjc_home_id"]] = hid
                tm_updates[hid] = (m["hkjc_home_id"], m["home_name_zh"])
            if not aid and m["hkjc_away_id"]:
                aid = int(hit["away_team_id"])
                tm_map[m["hkjc_away_id"]] = aid
                tm_updates[aid] = (m["hkjc_away_id"], m["away_name_zh"])
        if hit and not lid and m["hkjc_tournament_id"]:
            lid = int(hit["league_id"])
            lg_map[m["hkjc_tournament_id"]] = lid
            lg_updates[lid] = (m["hkjc_tournament_id"], m["tournament_name_zh"])

    _apply_links(db, tm_updates, lg_updates)
    if lg_zh_updates:
        db.executemany(
            "update public.leagues set name_zh = %s where id = %s",
            [(zh, lid) for lid, zh in lg_zh_updates.items()],
        )
    logging.info("HKJC mapping sync: +%d teams, +%d leagues linked, %d league names updated", len(tm_updates), len(lg_updates), len(lg_zh_updates))
    return len(tm_updates) + len(lg_updates)


def sync_hkjc_history(db: Database, proxy_url: str = "", days: int = 365) -> tuple[int, int]:
    sync_hkjc_team_names(db, proxy_url)
    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=days)

    # Sample Sat + Sun every 15 days across the past year (~24 weekend dates, covers both winter & summer HKJC leagues)
    target_dates: list[str] = []
    seen_d: set[str] = set()
    cur = end_dt - timedelta(days=1)
    while cur > start_dt:
        sat = cur - timedelta(days=(cur.weekday() - 5) % 7)
        for d in (sat, sat + timedelta(days=1)):
            ds = d.strftime("%Y-%m-%d")
            if d < end_dt and ds not in seen_d:
                seen_d.add(ds)
                target_dates.append(ds)
        cur -= timedelta(days=15)

    mapped_teams = {int(r["id"]) for r in db.fetch_all("select id from public.teams where hkjc_id is not null")}
    mapped_leagues = {int(r["id"]) for r in db.fetch_all("select id from public.leagues where hkjc_id is not null")}
    by_day: dict[str, list[dict[str, Any]]] = {}
    for w in _load_match_window(db, start_dt - timedelta(days=2), end_dt + timedelta(days=2)):
        by_day.setdefault(w["kickoff_at"].strftime("%Y-%m-%d"), []).append(w)

    tm_total, lg_total, matched = 0, 0, 0
    with httpx.Client(headers={"content-type": "application/json"}, timeout=25.0) as client:
        for d_str in target_dates:
            page, fetched, total, tm_updates, lg_updates = 1, 0, None, {}, {}
            while total is None or fetched < total:
                try:
                    data = _post_gql(proxy_url, {"query": _RESULTS_QUERY, "variables": {"startDate": d_str, "endDate": d_str, "startIndex": (page - 1) * 20 + 1, "endIndex": page * 20}}, client)
                except Exception as exc:
                    logging.warning("HKJC history %s p%d skipped: %s", d_str, page, exc)
                    break
                total = int((data.get("matchNumByDate") or {}).get("total") or 0)
                batch = data.get("matches") or []
                if not batch:
                    break
                fetched += len(batch)
                for raw in batch:
                    meta = _hkjc_match_meta(raw)
                    if _is_women_entry(meta):
                        continue
                    ko = meta["kickoff_at"]
                    cands = [w for d in (-1, 0, 1) for w in by_day.get((ko.astimezone(timezone.utc) + timedelta(days=d)).strftime("%Y-%m-%d"), ())]
                    if hit := match_hkjc_by_schedule(meta, cands, None, None):
                        hid, aid, lid = int(hit["home_team_id"]), int(hit["away_team_id"]), int(hit["league_id"])
                        if hid in mapped_teams and aid in mapped_teams and lid in mapped_leagues:
                            continue
                        matched += 1
                        if meta["hkjc_home_id"] and hid not in mapped_teams:
                            tm_updates[hid] = (meta["hkjc_home_id"], meta["home_name_zh"])
                            mapped_teams.add(hid)
                        if meta["hkjc_away_id"] and aid not in mapped_teams:
                            tm_updates[aid] = (meta["hkjc_away_id"], meta["away_name_zh"])
                            mapped_teams.add(aid)
                        if (tcode := (raw.get("tournament") or {}).get("code")) and lid not in mapped_leagues:
                            lg_updates[lid] = (str(tcode), meta["tournament_name_zh"])
                            mapped_leagues.add(lid)
                page += 1
            _apply_links(db, tm_updates, lg_updates)
            tm_total += len(tm_updates)
            lg_total += len(lg_updates)
            logging.info("HKJC weekend %s: %d fetched, +%d teams, +%d leagues", d_str, fetched, len(tm_updates), len(lg_updates))

    logging.info("HKJC history sync (%d weekend dates): %d matches -> +%d teams, +%d leagues", len(target_dates), matched, tm_total, lg_total)
    return tm_total, lg_total

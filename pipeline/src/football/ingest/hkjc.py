from __future__ import annotations

from datetime import datetime, timedelta, timezone
from difflib import SequenceMatcher
import logging
import time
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
    for attempt in range(3):
        try:
            res = client.post(url, json=payload) if client else httpx.post(url, headers={"content-type": "application/json"}, json=payload, timeout=25.0)
            if res.status_code in (429, 500, 502, 503, 504) and attempt < 2:
                time.sleep(2 ** (attempt + 1))
                continue
            res.raise_for_status()
            body = res.json()
            if body.get("errors"):
                logging.warning("HKJC GraphQL errors: %s", body["errors"])
            return body.get("data") or {}
        except httpx.TransportError:
            if attempt == 2:
                raise
            time.sleep(2 ** (attempt + 1))
    return {}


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


def _name_sim(a: str | None, b: str | None) -> float:
    return SequenceMatcher(None, (a or "").lower().strip(), (b or "").lower().strip()).ratio()


def match_hkjc_by_schedule(
    hkjc_match: dict[str, Any],
    candidates: list[dict[str, Any]],
    known_hid: int | None,
    known_aid: int | None,
) -> dict[str, Any] | None:
    best, best_score = None, 0.0
    for c in candidates:
        if abs((c["kickoff_at"] - hkjc_match["kickoff_at"]).total_seconds()) > 10_800:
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
    sync_hkjc_team_names(db, proxy_url)
    parsed = fetch_hkjc_matches(proxy_url)
    if not parsed:
        return 0

    now = datetime.now(timezone.utc)
    lg_map = {r["hkjc_id"]: int(r["id"]) for r in db.fetch_all("select id, hkjc_id from public.leagues where hkjc_id is not null")}
    tm_map = {r["hkjc_id"]: int(r["id"]) for r in db.fetch_all("select id, hkjc_id from public.teams where hkjc_id is not null")}
    window_matches = _load_match_window(db, now - timedelta(days=3), now + timedelta(days=14))
    by_pair: dict[tuple[int, int], list[dict[str, Any]]] = {}
    for w in window_matches:
        by_pair.setdefault((int(w["home_team_id"]), int(w["away_team_id"])), []).append(w)

    rows, tm_updates, lg_updates = [], {}, {}
    for m in parsed:
        hid, aid, lid = tm_map.get(m["hkjc_home_id"]), tm_map.get(m["hkjc_away_id"]), lg_map.get(m["hkjc_tournament_id"])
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
        rows.append((
            m["hkjc_match_id"], int(hit["id"]) if hit else None, lid, hid, aid, m["kickoff_at"],
            m["hkjc_tournament_id"], m["tournament_name_en"], m["tournament_name_zh"],
            m["hkjc_home_id"], m["home_name_en"], m["home_name_zh"],
            m["hkjc_away_id"], m["away_name_en"], m["away_name_zh"],
            m["is_neutral"], m["had_h"], m["had_d"], m["had_a"], m["hdc_line"], m["hdc_h"], m["hdc_a"],
        ))

    _apply_links(db, tm_updates, lg_updates)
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


def sync_hkjc_history(db: Database, proxy_url: str = "", days: int = 365, max_dates: int = 25) -> tuple[int, int]:
    sync_hkjc_team_names(db, proxy_url)
    end_dt = datetime.now(timezone.utc)
    start_dt = end_dt - timedelta(days=days)

    peak_rows = db.fetch_all(
        """
        with ranked as (
          select m.league_id, (m.kickoff_at at time zone 'Asia/Hong_Kong')::date as d, count(*) as n,
                 row_number() over (partition by m.league_id order by count(*) desc, max(m.kickoff_at) desc) as rn
          from public.matches m
          join public.leagues l on l.id = m.league_id
          join public.teams ht on ht.id = m.home_team_id
          join public.teams at on at.id = m.away_team_id
          where m.kickoff_at between %s and %s
            and (l.hkjc_id is null or ht.hkjc_id is null or at.hkjc_id is null)
          group by m.league_id, (m.kickoff_at at time zone 'Asia/Hong_Kong')::date
        )
        select d, sum(n) as unmapped from ranked where rn <= 2 group by d order by unmapped desc limit %s
        """,
        (start_dt, end_dt - timedelta(days=1), max_dates),
    )
    target_dates = [r["d"].strftime("%Y-%m-%d") for r in peak_rows]
    if not target_dates:
        logging.info("HKJC history sync: no unmapped peak dates found")
        return 0, 0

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
                    ko = datetime.fromisoformat(str(raw["kickOffTime"]))
                    trn, ht, at = raw.get("tournament") or {}, raw.get("homeTeam") or {}, raw.get("awayTeam") or {}
                    cands = [w for d in (-1, 0, 1) for w in by_day.get((ko.astimezone(timezone.utc) + timedelta(days=d)).strftime("%Y-%m-%d"), ())]
                    if hit := match_hkjc_by_schedule({"kickoff_at": ko, "home_name_en": ht.get("name_en"), "away_name_en": at.get("name_en")}, cands, None, None):
                        hid, aid, lid = int(hit["home_team_id"]), int(hit["away_team_id"]), int(hit["league_id"])
                        if hid in mapped_teams and aid in mapped_teams and lid in mapped_leagues:
                            continue
                        matched += 1
                        if ht.get("id") and hid not in mapped_teams:
                            tm_updates[hid] = (str(ht["id"]), ht.get("name_ch"))
                            mapped_teams.add(hid)
                        if at.get("id") and aid not in mapped_teams:
                            tm_updates[aid] = (str(at["id"]), at.get("name_ch"))
                            mapped_teams.add(aid)
                        if trn.get("code") and lid not in mapped_leagues:
                            lg_updates[lid] = (str(trn["code"]), trn.get("name_ch"))
                            mapped_leagues.add(lid)
                page += 1
            _apply_links(db, tm_updates, lg_updates)
            tm_total += len(tm_updates)
            lg_total += len(lg_updates)
            logging.info("HKJC peak date %s: %d fetched, +%d teams, +%d leagues", d_str, fetched, len(tm_updates), len(lg_updates))

    logging.info("HKJC history sync (%d peak dates): %d matches -> +%d teams, +%d leagues", len(target_dates), matched, tm_total, lg_total)
    return tm_total, lg_total

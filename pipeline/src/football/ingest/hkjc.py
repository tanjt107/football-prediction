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

_CHAMPION_QUERY = """
 query tournamentList($fbOddsTypes: [FBOddsType]!, $tournId: String, $tournProfileId: String, $subType: Int, $tournIds: [String]) {
 tournaments(fbOddsTypes: $fbOddsTypes, tournId: $tournId, tournProfileId: $tournProfileId, subType: $subType, tournIds: $tournIds) {
 id
 nameProfileId
 frontEndId
 code
 sequence
 name_en
 name_ch
 isInteractiveServiceAvailable
 poolInfo {
 normalPools
 inplayPools
 sellingPools
 }
 foPools(fbOddsTypes: $fbOddsTypes) {
 id
 instNo
 oddsType
 status
 name_en
 name_ch
 inplay
 expectedSuspendDateTime
 chpType
 lines {
 lineId
 status
 combinations {
 combId
 str
 status
 currentOdds
 selections {
 selId
 name_en
 name_ch
 str
 sequence
 }
 }
 }
 match {
 id
 status
 homeTeam {
 name_en
 }
 }
 }
 }
 }
 """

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


def _parse_odds(raw: Any) -> float | None:
    if raw in (None, "", "RFD", "SCR"):
        return None
    try:
        return float(raw)
    except (TypeError, ValueError):
        return None


def parse_hkjc_match(raw: dict[str, Any]) -> dict[str, Any]:
    had, hdc, hdc_line = {}, {}, None
    for pool in raw.get("foPools") or []:
        otype = pool.get("oddsType")
        for line in pool.get("lines") or []:
            combos = {str(c["str"]): val for c in (line.get("combinations") or []) if (val := _parse_odds(c.get("currentOdds"))) is not None}
            if otype == "HAD":
                had.update(combos)
            elif otype == "HDC" and (line.get("main") or hdc_line is None):
                hdc_line, hdc = line.get("condition"), combos

    return {
        "hkjc_match_id": str(raw["id"]),
        **_hkjc_match_meta(raw),
        "is_prematch": (raw.get("status") or "PREEVENT") == "PREEVENT",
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
    parsed = [m for r in raw if not _is_women_entry(m := parse_hkjc_match(r))]
    logging.info("HKJC fetched %d matches (%d kept after filtering women's)", len(raw), len(parsed))
    return parsed


def parse_hkjc_champion_odds(raw_tournaments: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for trn in raw_tournaments or []:
        if is_women_match(trn.get("name_en"), trn.get("name_ch")):
            continue
        tid = str(trn.get("id") or "")
        tcode = str(trn.get("code") or "") or None
        for pool in trn.get("foPools") or []:
            if pool.get("oddsType") != "CHP" or not (pid := str(pool.get("id") or "")):
                continue
            if is_women_match(pool.get("name_en"), pool.get("name_ch")):
                continue
            for line in pool.get("lines") or []:
                for combo in line.get("combinations") or []:
                    sels = combo.get("selections") or []
                    sel = sels[0] if sels else {}
                    if not (sid := str(sel.get("selId") or combo.get("combId") or "")):
                        continue
                    if is_women_match(sel.get("name_en"), sel.get("name_ch")):
                        continue
                    rows.append({
                        "hkjc_pool_id": pid,
                        "hkjc_selection_id": sid,
                        "hkjc_tournament_id": tid,
                        "hkjc_tournament_code": tcode,
                        "tournament_name_en": trn.get("name_en"),
                        "tournament_name_zh": trn.get("name_ch"),
                        "pool_name_en": pool.get("name_en"),
                        "pool_name_zh": pool.get("name_ch"),
                        "pool_status": pool.get("status"),
                        "selection_name_en": sel.get("name_en"),
                        "selection_name_zh": sel.get("name_ch"),
                        "selection_status": combo.get("status"),
                        "odds": _parse_odds(combo.get("currentOdds")),
                    })
    return rows


def fetch_hkjc_champion_odds(proxy_url: str = "") -> list[dict[str, Any]]:
    data = _post_gql(proxy_url, {
        "query": _CHAMPION_QUERY,
        "variables": {"fbOddsTypes": ["CHP"], "tournId": None, "tournProfileId": None, "subType": 0, "tournIds": None},
    })
    raw = data.get("tournaments") or []
    parsed = parse_hkjc_champion_odds(raw)
    logging.info("HKJC CHP fetched %d tournaments, %d selections", len(raw), len(parsed))
    return parsed


def _load_hkjc_maps(db: Database) -> tuple[dict[str, int], dict[str, int]]:
    lg_map = {r["hkjc_id"]: int(r["id"]) for r in db.fetch_all("select id, hkjc_id from public.leagues where hkjc_id is not null")}
    tm_map = {r["hkjc_id"]: int(r["id"]) for r in db.fetch_all("select id, hkjc_id from public.teams where hkjc_id is not null")}
    return lg_map, tm_map


def ingest_hkjc_champion_odds(
    db: Database,
    proxy_url: str = "",
    lg_map: dict[str, int] | None = None,
    tm_map: dict[str, int] | None = None,
) -> int:
    parsed = fetch_hkjc_champion_odds(proxy_url)
    if not parsed:
        return 0
    snap_date = datetime.now(timezone(timedelta(hours=8))).date()
    if lg_map is None or tm_map is None:
        lg_map, tm_map = _load_hkjc_maps(db)
    rows = [
        (
            snap_date, r["hkjc_pool_id"], r["hkjc_selection_id"], r["hkjc_tournament_id"], r["hkjc_tournament_code"],
            r["tournament_name_en"], r["tournament_name_zh"],
            lg_map.get(r["hkjc_tournament_code"] or "") or lg_map.get(r["hkjc_tournament_id"]),
            r["pool_name_en"], r["pool_name_zh"], r["pool_status"],
            r["selection_name_en"], r["selection_name_zh"], tm_map.get(r["hkjc_selection_id"]),
            r["selection_status"], r["odds"],
        )
        for r in parsed
    ]
    count = db.executemany(
        """
        insert into public.hkjc_champion_odds
          (snapshot_date, hkjc_pool_id, hkjc_selection_id, hkjc_tournament_id, hkjc_tournament_code,
           tournament_name_en, tournament_name_zh, league_id,
           pool_name_en, pool_name_zh, pool_status,
           selection_name_en, selection_name_zh, team_id,
           selection_status, odds, updated_at)
        values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now())
        on conflict (snapshot_date, hkjc_pool_id, hkjc_selection_id) do update set
          league_id = coalesce(excluded.league_id, public.hkjc_champion_odds.league_id),
          team_id = coalesce(excluded.team_id, public.hkjc_champion_odds.team_id),
          pool_status = excluded.pool_status,
          selection_status = excluded.selection_status,
          odds = excluded.odds,
          updated_at = now()
        """,
        rows,
    )
    logging.info("Upserted %d HKJC champion odds rows for %s", count, snap_date)
    return count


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
    sync_hkjc_team_names(db, proxy_url)
    lg_map, tm_map = _load_hkjc_maps(db)
    parsed = fetch_hkjc_matches(proxy_url)
    count = 0
    if parsed:
        now = datetime.now(timezone.utc)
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
            pre = bool(m.get("is_prematch", True)) and m["kickoff_at"] > now
            rows.append((
                m["hkjc_match_id"], int(hit["id"]) if hit else None, lid, hid, aid, m["kickoff_at"],
                m["hkjc_tournament_id"], m["tournament_name_en"], m["tournament_name_zh"],
                m["hkjc_home_id"], m["home_name_en"], m["home_name_zh"],
                m["hkjc_away_id"], m["away_name_en"], m["away_name_zh"],
                m["is_neutral"],
                m["had_h"] if pre else None, m["had_d"] if pre else None, m["had_a"] if pre else None,
                m["hdc_line"] if pre else None, m["hdc_h"] if pre else None, m["hdc_a"] if pre else None,
                m["had_h"] if pre else None, m["had_d"] if pre else None, m["had_a"] if pre else None,
                m["hdc_line"] if pre else None, m["hdc_h"] if pre else None, m["hdc_a"] if pre else None,
                pre,
            ))

        _apply_links(db, tm_updates, lg_updates)
        count = db.executemany(
            """
            insert into public.hkjc_odds
              (hkjc_match_id, match_id, league_id, home_team_id, away_team_id, kickoff_at,
               hkjc_tournament_id, tournament_name_en, tournament_name_zh,
               hkjc_home_id, home_name_en, home_name_zh, hkjc_away_id, away_name_en, away_name_zh,
               is_neutral, had_h, had_d, had_a, hdc_line, hdc_h, hdc_a,
               open_had_h, open_had_d, open_had_a, open_hdc_line, open_hdc_h, open_hdc_a,
               is_prematch_close, updated_at)
            values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now())
            on conflict (hkjc_match_id) do update set
              match_id = coalesce(excluded.match_id, public.hkjc_odds.match_id),
              league_id = coalesce(excluded.league_id, public.hkjc_odds.league_id),
              home_team_id = coalesce(excluded.home_team_id, public.hkjc_odds.home_team_id),
              away_team_id = coalesce(excluded.away_team_id, public.hkjc_odds.away_team_id),
              open_had_h = coalesce(public.hkjc_odds.open_had_h, excluded.open_had_h),
              open_had_d = coalesce(public.hkjc_odds.open_had_d, excluded.open_had_d),
              open_had_a = coalesce(public.hkjc_odds.open_had_a, excluded.open_had_a),
              open_hdc_line = coalesce(public.hkjc_odds.open_hdc_line, excluded.open_hdc_line),
              open_hdc_h = coalesce(public.hkjc_odds.open_hdc_h, excluded.open_hdc_h),
              open_hdc_a = coalesce(public.hkjc_odds.open_hdc_a, excluded.open_hdc_a),
              had_h = case when excluded.is_prematch_close then coalesce(excluded.had_h, public.hkjc_odds.had_h) else public.hkjc_odds.had_h end,
              had_d = case when excluded.is_prematch_close then coalesce(excluded.had_d, public.hkjc_odds.had_d) else public.hkjc_odds.had_d end,
              had_a = case when excluded.is_prematch_close then coalesce(excluded.had_a, public.hkjc_odds.had_a) else public.hkjc_odds.had_a end,
              hdc_line = case when excluded.is_prematch_close then coalesce(excluded.hdc_line, public.hkjc_odds.hdc_line) else public.hkjc_odds.hdc_line end,
              hdc_h = case when excluded.is_prematch_close then coalesce(excluded.hdc_h, public.hkjc_odds.hdc_h) else public.hkjc_odds.hdc_h end,
              hdc_a = case when excluded.is_prematch_close then coalesce(excluded.hdc_a, public.hkjc_odds.hdc_a) else public.hkjc_odds.hdc_a end,
              is_prematch_close = public.hkjc_odds.is_prematch_close or excluded.is_prematch_close,
              updated_at = now()
            """,
            rows,
        )
        logging.info("Upserted %d HKJC odds rows", count)

    try:
        ingest_hkjc_champion_odds(db, proxy_url, lg_map=lg_map, tm_map=tm_map)
    except Exception as exc:
        logging.warning("HKJC champion odds ingest skipped: %s", exc)
    return count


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

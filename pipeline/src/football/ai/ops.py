from __future__ import annotations

import json
import logging
import time
from typing import Literal

import httpx
from pydantic import BaseModel, Field

from football.ai.client import LLMClient
from football.db import Database
from football.model.simulator import SimMatch, SimTeam, simulate_knockout_bracket, simulate_league


class TeamEnrichment(BaseModel):
    team_id: int
    name_zh: str | None = None
    hkjc_id: str | None = None
    transfermarkt_id: int | None = None


class TeamEnrichmentBatch(BaseModel):
    items: list[TeamEnrichment]


class LeagueEnrichment(BaseModel):
    league_id: int
    name_zh: str | None = None
    hkjc_id: str | None = None
    transfermarkt_id: str | None = None
    display_order: int = 50
    is_simulate: bool = False


class LeagueEnrichmentBatch(BaseModel):
    items: list[LeagueEnrichment]


class SimConfigSpec(BaseModel):
    kind: Literal["league", "split", "groups", "knockout"]
    split_size: int | None = None
    top_spots: int = Field(default=4, ge=0, le=16)
    relegation_spots: int = Field(default=3, ge=0, le=8)
    round_names: list[str] = Field(default_factory=list)
    two_legs_rounds: list[str] = Field(default_factory=list)


class SimConfigItem(SimConfigSpec):
    league_id: int


class SimConfigBatch(BaseModel):
    items: list[SimConfigItem]


def validate_sim_config_dry_run(spec: SimConfigSpec) -> bool:
    teams = [SimTeam(i, 0.2 - 0.1 * i, -0.1 + 0.05 * i, group="A" if spec.kind == "groups" else None) for i in range(1, 5)]
    matches = [SimMatch(a.team_id, b.team_id) for a in teams for b in teams if a.team_id != b.team_id]
    try:
        if spec.kind == "knockout":
            rounds = spec.round_names or ["semi_finals", "final"]
            out = simulate_knockout_bracket(teams, [(1, 2), (3, 4)], rounds[-2:], 0.3, 0.12, -0.05, set(spec.two_legs_rounds), n_sims=50, seed=1)
            return abs(sum(r.get("winner", 0.0) for r in out.values()) - 1.0) < 0.05
        split = spec.split_size if spec.kind == "split" and spec.split_size and 0 < spec.split_size < 4 else None
        out_l = simulate_league(teams, matches, 0.3, 0.12, -0.05, n_sims=50, seed=1, split_size=split)
        return abs(sum(r.positions.get("_1", 0.0) for r in out_l) - 1.0) < 0.05
    except Exception as exc:
        logging.warning("SimConfig dry-run failed for %s: %s", spec, exc)
        return False


def _wikidata_info(client: httpx.Client, name: str, is_league: bool, state: dict[str, bool]) -> tuple[str | None, str | None]:
    if state["throttled"]:
        return None, None
    prop = "P7441" if is_league else "P7223"
    try:
        time.sleep(0.35)
        r1 = client.get("https://www.wikidata.org/w/api.php", params={"action": "wbsearchentities", "search": name, "language": "en", "format": "json", "limit": 3})
        if r1.status_code == 429:
            state["throttled"] = True
            return None, None
        qids = [h["id"] for h in (r1.json().get("search") or [])]
        if not qids:
            return None, None
        time.sleep(0.35)
        r2 = client.get("https://www.wikidata.org/w/api.php", params={"action": "wbgetentities", "ids": "|".join(qids), "props": "claims|labels", "languages": "zh-hk|zh-hant|zh-tw", "format": "json"})
        if r2.status_code == 429:
            state["throttled"] = True
            return None, None
        entities = r2.json().get("entities", {})
        for qid in qids:
            ent = entities.get(qid) or {}
            claims = ent.get("claims", {}).get(prop) or []
            if claims and (val := claims[0].get("mainsnak", {}).get("datavalue", {}).get("value")):
                labels = ent.get("labels", {})
                zh = next((labels[k]["value"] for k in ("zh-hk", "zh-hant", "zh-tw") if k in labels), None)
                return str(val), zh
    except Exception:
        return None, None
    return None, None


def _sync_league_names_from_hkjc(db: Database) -> None:
    db.execute(
        """
        update public.leagues l set name_zh = o.tournament_name_zh
        from (select distinct hkjc_tournament_id, tournament_name_zh from public.hkjc_odds where hkjc_tournament_id is not null and tournament_name_zh is not null) o
        where l.hkjc_id = o.hkjc_tournament_id and (l.name_zh is null or l.name_zh <> o.tournament_name_zh)
        """
    )


def resolve_unmatched_entities(db: Database, llm: LLMClient, batch_size: int = 25, max_batches: int = 5) -> None:
    _sync_league_names_from_hkjc(db)
    state = {"throttled": False}
    headers = {"User-Agent": "FootballAnalysisBot/3.0 (https://github.com/football-prediction; contact@football-analysis)"}
    with httpx.Client(headers=headers, timeout=8.0) as wd:
        hkjc_lgs = db.fetch_all("select distinct hkjc_tournament_id as hkjc_id, tournament_name_en, tournament_name_zh from public.hkjc_odds where hkjc_tournament_id is not null")
        for _ in range(max_batches):
            leagues = db.fetch_all(
                "select id, footystats_name, country, type, format, is_league, hkjc_id, transfermarkt_id, name_zh, display_order, is_simulate from public.leagues where ai_verified_at is null order by display_order, id limit %s",
                (batch_size,),
            )
            if not leagues:
                break
            items = []
            for lg in leagues:
                tm_id, wd_zh = (None, None) if lg["transfermarkt_id"] and lg["name_zh"] else _wikidata_info(wd, lg["footystats_name"], True, state)
                items.append({**lg, "wikidata_tm_id": tm_id, "wikidata_zh": wd_zh})
            try:
                res = llm.complete_json(
                    "Map competitions to HK Traditional Chinese names (always provide name_zh; prefer hkjc_tournaments or existing name_zh, fallback wikidata_zh or HK translation), HKJC code, Transfermarkt slug ID, display_order (1=HKPL, 10-20=top leagues, 50=other), and is_simulate (preserve existing true). Only use null for hkjc_id/transfermarkt_id if uncertain.",
                    json.dumps({"leagues": items, "hkjc_tournaments": hkjc_lgs}, ensure_ascii=False),
                    LeagueEnrichmentBatch,
                )
                db.executemany(
                    "update public.leagues set name_zh=coalesce(name_zh,%s), hkjc_id=coalesce(hkjc_id,%s), transfermarkt_id=coalesce(transfermarkt_id,%s), display_order=least(display_order,%s), is_simulate=(is_simulate or %s), ai_verified_at=now() where id=%s",
                    [(x.name_zh, x.hkjc_id, x.transfermarkt_id, x.display_order, x.is_simulate, x.league_id) for x in res.items],
                )
            except Exception as exc:
                logging.warning("League AI resolution skipped: %s", exc)
                break

        hkjc_tms = db.fetch_all(
            """
            select distinct hkjc_home_id as hkjc_id, home_name_en as name_en, home_name_zh as name_zh from public.hkjc_odds where home_team_id is null and hkjc_home_id is not null
            union
            select distinct hkjc_away_id, away_name_en, away_name_zh from public.hkjc_odds where away_team_id is null and hkjc_away_id is not null
            limit 80
            """
        )
        for _ in range(max_batches):
            teams = db.fetch_all(
                """
                select t.id, t.name_en, t.country, t.type, t.hkjc_id, t.transfermarkt_id, t.name_zh
                from public.teams t
                left join public.leagues l on l.id = t.league_id
                where t.ai_verified_at is null and (t.name_zh is null or t.transfermarkt_id is null)
                order by exists (select 1 from public.matches m where m.status = 'incomplete' and t.id in (m.home_team_id, m.away_team_id)) desc,
                         coalesce(l.display_order, 99) asc, t.id asc
                limit %s
                """,
                (batch_size,),
            )
            if not teams:
                break
            items = []
            for t in teams:
                tm_id, wd_zh = (None, None) if t["transfermarkt_id"] else _wikidata_info(wd, t["name_en"], False, state)
                items.append({**t, "wikidata_tm_id": tm_id, "wikidata_zh": wd_zh})
            try:
                res = llm.complete_json(
                    "Map teams to HK Traditional Chinese names (always provide name_zh; prefer hkjc_teams or existing name_zh, fallback wikidata_zh or HK transliteration), HKJC IDs, and numeric Transfermarkt IDs. Only use null for hkjc_id/transfermarkt_id if uncertain.",
                    json.dumps({"teams": items, "hkjc_teams": hkjc_tms}, ensure_ascii=False),
                    TeamEnrichmentBatch,
                )
                db.executemany(
                    "update public.teams set name_zh=coalesce(name_zh,%s), hkjc_id=coalesce(hkjc_id,%s), transfermarkt_id=coalesce(transfermarkt_id,%s), ai_verified_at=now() where id=%s",
                    [(x.name_zh, x.hkjc_id, x.transfermarkt_id, x.team_id) for x in res.items],
                )
            except Exception as exc:
                logging.warning("Team AI resolution skipped: %s", exc)
                break


def ensure_simulation_configs(db: Database, llm: LLMClient) -> None:
    missing = db.fetch_all(
        "select id as league_id, footystats_name, country, type, format, is_league from public.leagues where is_simulate and season_status != 'Completed' and sim_config is null"
    )
    if not missing:
        return
    try:
        batch = llm.complete_json(
            "For each league, return simulation config (league, split, groups, or knockout) with top_spots, relegation_spots, split_size if split league (e.g. HKPL/Scotland), and knockout round_names.",
            json.dumps(missing, ensure_ascii=False),
            SimConfigBatch,
        )
        for item in batch.items:
            if validate_sim_config_dry_run(item):
                db.execute("update public.leagues set sim_config = %s where id = %s", (item.model_dump(exclude={"league_id"}), item.league_id))
            else:
                logging.warning("Rejected invalid AI sim_config for league_id=%s", item.league_id)
    except Exception as exc:
        logging.warning("Sim config generation skipped: %s", exc)

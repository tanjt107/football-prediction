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
    name_zh: str
    hkjc_id: str | None = None
    transfermarkt_id: int | None = None


class TeamEnrichmentBatch(BaseModel):
    items: list[TeamEnrichment]


class LeagueEnrichment(BaseModel):
    league_id: int
    name_zh: str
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


def _wikidata_tm_id(client: httpx.Client, name: str, is_league: bool, state: dict[str, bool]) -> str | None:
    if state["throttled"]:
        return None
    prop = "P7441" if is_league else "P7223"
    try:
        time.sleep(0.35)
        r1 = client.get(
            "https://www.wikidata.org/w/api.php",
            params={"action": "wbsearchentities", "search": name, "language": "en", "format": "json", "limit": 3},
        )
        if r1.status_code == 429:
            state["throttled"] = True
            return None
        qids = [h["id"] for h in (r1.json().get("search") or [])]
        if not qids:
            return None
        time.sleep(0.35)
        r2 = client.get(
            "https://www.wikidata.org/w/api.php",
            params={"action": "wbgetentities", "ids": "|".join(qids), "props": "claims", "format": "json"},
        )
        if r2.status_code == 429:
            state["throttled"] = True
            return None
        entities = r2.json().get("entities", {})
        for qid in qids:
            claims = (entities.get(qid) or {}).get("claims", {}).get(prop) or []
            if claims and (val := claims[0].get("mainsnak", {}).get("datavalue", {}).get("value")):
                return str(val)
    except Exception:
        return None
    return None


def resolve_unmatched_entities(db: Database, llm: LLMClient, batch_size: int = 20) -> None:
    state = {"throttled": False}
    headers = {"User-Agent": "FootballAnalysisBot/3.0 (https://github.com/football-prediction; contact@football-analysis)"}
    with httpx.Client(headers=headers, timeout=8.0) as wd:
        leagues = db.fetch_all(
            "select id, footystats_name, country, type, format, is_league from public.leagues where ai_verified_at is null limit %s",
            (batch_size,),
        )
        if leagues:
            hkjc = db.fetch_all("select distinct hkjc_tournament_id as hkjc_id, tournament_name_en, tournament_name_zh from public.hkjc_odds where hkjc_tournament_id is not null")
            payload = {"leagues": [{**lg, "wikidata_tm_id": _wikidata_tm_id(wd, lg["footystats_name"], True, state)} for lg in leagues], "hkjc_tournaments": hkjc}
            try:
                res = llm.complete_json(
                    "Map competitions to HK Traditional Chinese names, Transfermarkt slug IDs, display_order (1=HKPL, 10-20=top leagues, 50=other), and is_simulate (true for major leagues/cups).",
                    json.dumps(payload, ensure_ascii=False),
                    LeagueEnrichmentBatch,
                )
                db.executemany(
                    "update public.leagues set name_zh=%s, hkjc_id=coalesce(%s,hkjc_id), transfermarkt_id=coalesce(%s,transfermarkt_id), display_order=%s, is_simulate=%s, ai_verified_at=now() where id=%s",
                    [(x.name_zh, x.hkjc_id, x.transfermarkt_id, x.display_order, x.is_simulate, x.league_id) for x in res.items],
                )
            except Exception as exc:
                logging.warning("League AI resolution skipped: %s", exc)

        teams = db.fetch_all("select id, name_en, country, type from public.teams where ai_verified_at is null limit %s", (batch_size,))
        if teams:
            hkjc = db.fetch_all(
                """
                select distinct hkjc_home_id as hkjc_id, home_name_en as name_en, home_name_zh as name_zh from public.hkjc_odds where home_team_id is null and hkjc_home_id is not null
                union
                select distinct hkjc_away_id, away_name_en, away_name_zh from public.hkjc_odds where away_team_id is null and hkjc_away_id is not null
                limit 80
                """
            )
            payload = {"teams": [{**t, "wikidata_tm_id": _wikidata_tm_id(wd, t["name_en"], False, state)} for t in teams], "hkjc_teams": hkjc}
            try:
                res = llm.complete_json(
                    "Map teams to HK Traditional Chinese names (matching HKJC when available), HKJC IDs, and numeric Transfermarkt IDs. Use null if uncertain.",
                    json.dumps(payload, ensure_ascii=False),
                    TeamEnrichmentBatch,
                )
                db.executemany(
                    "update public.teams set name_zh=%s, hkjc_id=coalesce(%s,hkjc_id), transfermarkt_id=coalesce(%s,transfermarkt_id), ai_verified_at=now() where id=%s",
                    [(x.name_zh, x.hkjc_id, x.transfermarkt_id, x.team_id) for x in res.items],
                )
            except Exception as exc:
                logging.warning("Team AI resolution skipped: %s", exc)


def ensure_simulation_configs(db: Database, llm: LLMClient) -> None:
    missing = db.fetch_all(
        "select id, footystats_name, country, type, format, is_league from public.leagues where is_simulate and season_status != 'Completed' and sim_config is null"
    )
    for lg in missing:
        try:
            spec = llm.complete_json(
                "Return simulation config (league, split, groups, or knockout) with top_spots, relegation_spots, split_size if split league, and knockout round_names.",
                json.dumps(lg, ensure_ascii=False),
                SimConfigSpec,
            )
            if validate_sim_config_dry_run(spec):
                db.execute("update public.leagues set sim_config = %s where id = %s", (spec.model_dump(), lg["id"]))
            else:
                logging.warning("Rejected invalid AI sim_config for %s", lg["footystats_name"])
        except Exception as exc:
            logging.warning("Sim config generation skipped for %s: %s", lg["footystats_name"], exc)

from __future__ import annotations

from datetime import datetime, timedelta, timezone
import logging
from typing import Any, Literal

import numpy as np

from football.config import CUP_SIM_DEFAULTS, DEFAULT_PARAMS, LEAGUE_DISPLAY_ORDER, LEAGUE_SIM_DEFAULTS, SOLVER_THRESHOLDS, CupSimConfig, ModelParams
from football.db import Database
from football.model.calibration import evaluate_predictions
from football.model.probs import (
    DEFAULT_RHO,
    devig_probs,
    expected_goals,
    kelly_fraction,
    match_outcome,
    match_probs,
    settle_had,
    settle_hdc,
    shrink_divergence,
)
from football.model.simulator import SimMatch, SimMatchImportance, SimTeam, normalize_round_key, simulate_cup, simulate_league
from football.model.solver import MatchInput, TeamInput, fit_dixon_coles
from football.model.tune import iter_walk_forward, tune_hyperparameters

TeamType = Literal["Club", "International"]

_INSERT_TEAM_RATINGS = (
    "insert into public.team_ratings (run_id, solver_id, team_type, offence, defence, rating, rating_linear, rank) "
    "values (%s,%s,%s,%s,%s,%s,%s,%s)"
)


def _active_params(db: Database, team_type: TeamType) -> tuple[int | None, ModelParams]:
    row = db.fetch_one("select id, params from public.model_config where team_type = %s and is_active limit 1", (team_type,))
    return (int(row["id"]), ModelParams.model_validate(row["params"])) if row else (None, DEFAULT_PARAMS[team_type])


def _load_inputs(db: Database, team_type: TeamType) -> tuple[list[MatchInput], list[TeamInput]]:
    teams = [
        TeamInput(str(r["solver_id"]), r["primary_league"])
        for r in db.fetch_all(
            """
            select distinct on (t.solver_id) t.solver_id, l.footystats_name as primary_league
            from public.teams t left join public.leagues l on t.league_id = l.id
            where t.type = %s order by t.solver_id, (t.league_id is not null) desc, t.id asc
            """,
            (team_type,),
        )
    ]
    rows = db.fetch_all(
        """
        select m.id, l.division, l.is_league, l.footystats_name,
               ht.solver_id as home_id, at.solver_id as away_id, ht.country as hc, at.country as ac,
               m.kickoff_at, m.home_goals, m.away_goals, m.home_xg, m.away_xg, m.is_neutral
        from public.matches m
        join public.leagues l on m.league_id = l.id
        join public.teams ht on m.home_team_id = ht.id
        join public.teams at on m.away_team_id = at.id
        where m.status = 'complete' and m.home_goals is not null and m.away_goals is not null
          and l.type = %s and ht.type = %s and at.type = %s and ht.solver_id <> at.solver_id
        """,
        (team_type, team_type, team_type),
    )
    matches = []
    for r in rows:
        lname = str(r["footystats_name"] or "").lower()
        tier = "friendly" if "friendl" in lname else ("league" if r["is_league"] or "international" in lname or "champions" in lname else "cup")
        matches.append(
            MatchInput(
                int(r["id"]), str(r["division"]), str(r["home_id"]), str(r["away_id"]),
                r["kickoff_at"], int(r["home_goals"]), int(r["away_goals"]),
                r["home_xg"], r["away_xg"], bool(r["is_neutral"]),
                (not r["is_league"]) and (r["hc"] != r["ac"]), tier,
            )
        )
    return matches, teams


def _to_sim_match(m: dict[str, Any]) -> SimMatch:
    mid = int(m["id"]) if m.get("id") is not None else None
    return SimMatch(int(m["home_team_id"]), int(m["away_team_id"]), m["home_goals"], m["away_goals"], bool(m["is_neutral"]), mid)


DIVERGENCE_ALERT_THRESHOLD = 0.12


def _collect_picks(match_id: int, market: str, line: str | None, pairs: list[tuple[str, float, float | None]]) -> list[tuple]:
    mkt_probs, overround = devig_probs([odd for _, _, odd in pairs])
    out = []
    for (sel, prob, odd), mkt_p in zip(pairs, mkt_probs):
        if not odd or prob < 0.25:
            continue
        odd_f = float(odd)
        raw_edge = prob * odd_f - 1.0
        div = (prob - mkt_p) if mkt_p is not None else None
        p_eff = shrink_divergence(prob, mkt_p)
        eff_edge, stake = kelly_fraction(p_eff, odd_f)
        if raw_edge > 0.03 and eff_edge > 0.03 and stake >= 0.005:
            out.append((
                match_id,
                market,
                sel,
                line,
                round(prob, 4),
                odd_f,
                round(raw_edge, 4),
                round(stake, 4),
                round(mkt_p, 4) if mkt_p is not None else None,
                round(overround, 4) if overround is not None else None,
                round(div, 4) if div is not None else None,
                bool(div is not None and div > DIVERGENCE_ALERT_THRESHOLD),
            ))
    return out


def run_solve(db: Database, team_type: TeamType) -> None:
    now = datetime.now(timezone.utc)
    config_id, params = _active_params(db, team_type)
    matches, teams = _load_inputs(db, team_type)
    if not matches:
        return

    min_tm, min_br = SOLVER_THRESHOLDS[team_type]
    res = fit_dixon_coles(matches, teams, as_of=now, params=params, min_team_matches=min_tm, min_league_bridges=min_br)
    today_run = db.fetch_one(
        "select id from public.solver_runs where team_type = %s and (as_of at time zone 'UTC')::date = %s order by as_of desc limit 1",
        (team_type, now.date()),
    )
    if today_run:
        run_id = int(today_run["id"])
        db.execute("update public.solver_runs set config_id=%s, as_of=%s, rho=%s, converged=%s where id=%s", (config_id, now, res.rho, res.converged, run_id))
        db.execute("delete from public.league_ratings where run_id = %s", (run_id,))
        db.execute("delete from public.team_ratings where run_id = %s", (run_id,))
    else:
        run_id = int(
            db.fetch_one(
                "insert into public.solver_runs (team_type, config_id, as_of, rho, converged) values (%s,%s,%s,%s,%s) returning id",
                (team_type, config_id, now, res.rho, res.converged),
            )["id"]
        )

    db.executemany(
        "insert into public.league_ratings (run_id, division, avg_goal, home_adv) values (%s,%s,%s,%s)",
        [(run_id, lg.division, lg.avg_goal, lg.home_adv) for lg in res.leagues],
    )
    active_ids: set[str] | None = None
    if team_type == "Club":
        active_ids = {
            str(r["solver_id"])
            for r in db.fetch_all(
                """
                select distinct t.solver_id from public.teams t
                join public.leagues l on l.id = t.league_id
                where t.type = 'Club' and l.is_league and l.latest_season_id is not null
                  and (l.hkjc_id is not null or l.country in ('Hong Kong', 'China'))
                  and exists (select 1 from public.matches m where m.season_id = l.latest_season_id and t.id in (m.home_team_id, m.away_team_id))
                """
            )
        }
    rated = sorted((t for t in res.teams if t.in_team_rating and (active_ids is None or t.id in active_ids)), key=lambda t: -t.rating_linear)
    rank_map = {t.id: i for i, t in enumerate(rated, start=1)}

    db.executemany(
        _INSERT_TEAM_RATINGS,
        [(run_id, t.id, team_type, t.offence, t.defence, t.rating, t.rating_linear, rank_map.get(t.id)) for t in res.teams],
    )
    db.executemany(
        "update public.leagues set display_order = %s where footystats_name = %s and type = %s",
        [(ord_v, name, team_type) for name, ord_v in LEAGUE_DISPLAY_ORDER.items()],
    )
    db.execute(
        """
        update public.leagues set display_order = case
          when type = 'International' or hkjc_id is not null or country in ('Hong Kong', 'China') then least(display_order, 50)
          else greatest(display_order, 90)
        end where type = %s
        """,
        (team_type,),
    )
    db.execute("update public.teams set in_team_rating = false where type = %s", (team_type,))
    db.executemany(
        "update public.teams set in_team_rating = true where solver_id = %s and type = %s",
        [(tid, team_type) for tid in rank_map],
    )

    lg_map, tm_map = {lg.division: lg for lg in res.leagues}, {t.id: t for t in res.teams}
    upcoming = db.fetch_all(
        """
        select m.id, l.division, ht.solver_id as hid, at.solver_id as aid, m.is_neutral,
               o.had_h, o.had_d, o.had_a, o.hdc_line, o.hdc_h, o.hdc_a
        from public.matches m
        join public.leagues l on m.league_id = l.id
        join public.teams ht on m.home_team_id = ht.id
        join public.teams at on m.away_team_id = at.id
        left join lateral (
          select had_h, had_d, had_a, hdc_line, hdc_h, hdc_a
          from public.hkjc_odds
          where match_id = m.id
          order by abs(extract(epoch from (kickoff_at - m.kickoff_at))) asc, updated_at desc
          limit 1
        ) o on true
        where m.status = 'incomplete' and l.type = %s and m.kickoff_at <= now() + interval '14 days'
        """,
        (team_type,),
    )

    preds, picks = [], []
    for u in upcoming:
        if not ((lg := lg_map.get(u["division"])) and (ht := tm_map.get(u["hid"])) and (at := tm_map.get(u["aid"]))):
            continue
        mid = int(u["id"])
        he, ae = expected_goals(lg.avg_goal, lg.home_adv, ht.offence, ht.defence, at.offence, at.defence, bool(u["is_neutral"]))
        ph, pd, pa = match_probs(he, ae, "0", res.rho)
        preds.extend((mid, pm, run_id, round(he, 3), round(ae, 3), round(ph, 4), round(pd, 4), round(pa, 4)) for pm in (False, True))
        picks.extend(_collect_picks(mid, "HAD", None, [("H", ph, u["had_h"]), ("D", pd, u["had_d"]), ("A", pa, u["had_a"])]))
        if u["hdc_line"]:
            ah_h, _, ah_a = match_probs(he, ae, str(u["hdc_line"]), res.rho)
            if (non_push := ah_h + ah_a) > 0:
                # Push returns stake, so Kelly & fair odds depend on conditional no-push win prob
                picks.extend(_collect_picks(mid, "HDC", str(u["hdc_line"]), [("H", ah_h / non_push, u["hdc_h"]), ("A", ah_a / non_push, u["hdc_a"])]))

    db.executemany(
        """
        insert into public.match_predictions (match_id, is_prematch, run_id, home_exp, away_exp, prob_home, prob_draw, prob_away, updated_at)
        values (%s,%s,%s,%s,%s,%s,%s,%s,now())
        on conflict (match_id, is_prematch) do update set
          run_id=excluded.run_id, home_exp=excluded.home_exp, away_exp=excluded.away_exp,
          prob_home=excluded.prob_home, prob_draw=excluded.prob_draw, prob_away=excluded.prob_away, updated_at=now()
        """,
        preds,
    )
    db.execute("delete from public.value_picks where match_id in (select m.id from public.matches m join public.leagues l on l.id = m.league_id where l.type = %s)", (team_type,))
    db.executemany(
        """
        insert into public.value_picks
          (match_id, market, selection, line, model_prob, hkjc_odds, edge, kelly_fraction,
           market_prob, overround, divergence, is_divergence_alert, updated_at)
        values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now())
        on conflict (match_id, market, selection) do update set
          line=excluded.line, model_prob=excluded.model_prob, hkjc_odds=excluded.hkjc_odds,
          edge=excluded.edge, kelly_fraction=excluded.kelly_fraction,
          market_prob=excluded.market_prob, overround=excluded.overround,
          divergence=excluded.divergence, is_divergence_alert=excluded.is_divergence_alert,
          updated_at=now()
        """,
        picks,
    )
    logging.info("Solved %s: run=%d teams=%d rho=%.4f preds=%d picks=%d", team_type, run_id, len(res.teams), res.rho, len(preds) // 2, len(picks))


def _find_ko_stage(
    stages: list[dict[str, Any]], m_rows: list[dict[str, Any]], knockout_stages: list[str] | None,
) -> tuple[list[SimMatch], str] | None:
    if knockout_stages:
        by_name = {str(st.get("round") or "").strip().lower(): st for st in stages if st.get("round_id")}
        candidates = [by_name[k] for nm in reversed(knockout_stages) if (k := nm.strip().lower()) in by_name]
    else:
        candidates = [
            st for st in reversed(stages)
            if st.get("round_id") and not any(x in str(st.get("round") or "").lower() for x in ("3rd place", "third place"))
        ]
    for st in candidates:
        rid = int(st["round_id"])
        if cand := [_to_sim_match(m) for m in m_rows if m["round_id"] is not None and int(m["round_id"]) == rid]:
            return cand, str(st.get("round") or "")
    return None


def _select_cup_stages(
    stages: list[dict[str, Any]], m_rows: list[dict[str, Any]], cfg: CupSimConfig,
) -> tuple[list[tuple[str, list[int]]], list[SimMatch], list[SimMatch] | None, str | None] | None:
    if cfg.format == "knockout":
        found = _find_ko_stage(stages, m_rows, cfg.knockout_stages)
        if not found:
            return None
        cand, ko_name = found
        ko_tids = list(dict.fromkeys(tid for m in cand for tid in (m.home_id, m.away_id)))
        return [("Knockout", ko_tids)], [], cand, ko_name

    target_group = cfg.group_stage.strip().lower() if cfg.group_stage else None
    stage_idx, stage = next(
        (
            (i, st)
            for i, st in enumerate(stages)
            if (st.get("teams") or st.get("groups"))
            and (target_group is None or str(st.get("round") or "").strip().lower() == target_group)
        ),
        (None, None),
    )
    if stage is None or stage_idx is None:
        return None

    groups_map = (
        [(g["name"], [int(x) for x in g["teams"]]) for g in stage["groups"] if g.get("teams")]
        if stage.get("groups")
        else [("League", [int(x) for x in stage["teams"]])]
    )
    stage_ms = [_to_sim_match(m) for m in m_rows if m["round_id"] is None or int(m["round_id"]) == int(stage["round_id"])]
    found = _find_ko_stage(stages if cfg.knockout_stages else stages[stage_idx + 1 :], m_rows, cfg.knockout_stages)
    ko_ms, ko_name = found if found else (None, None)
    return groups_map, stage_ms, ko_ms, ko_name


def _resolve_cup_bracket(
    bracket: dict[str, list[list[int | str]]] | None, t_rows: list[dict[str, Any]],
) -> dict[str, list[tuple[int, int]]] | None:
    if not bracket:
        return None
    lookup: dict[int | str, int] = {}
    for r in t_rows:
        tid = int(r["id"])
        lookup[tid] = tid
        lookup[str(tid)] = tid
        if r.get("solver_id") is not None:
            lookup[str(r["solver_id"]).strip().lower()] = tid
    resolved: dict[str, list[tuple[int, int]]] = {}
    for rkey, pairs in bracket.items():
        out_pairs: list[tuple[int, int]] = []
        for pair in pairs:
            if len(pair) != 2:
                continue
            a = lookup.get(pair[0] if isinstance(pair[0], int) else str(pair[0]).strip().lower())
            b = lookup.get(pair[1] if isinstance(pair[1], int) else str(pair[1]).strip().lower())
            if a is not None and b is not None:
                out_pairs.append((a, b))
        if len(out_pairs) == len(pairs) and out_pairs:
            resolved[normalize_round_key(rkey)] = out_pairs
    return resolved or None


def run_simulate(db: Database, n_sims: int = 10_000) -> None:
    db.execute("delete from public.simulations where league_id in (select id from public.leagues where not is_simulate or season_status = 'Completed')")
    db.execute(
        """
        delete from public.match_importance
        where match_id in (
          select m.id from public.matches m
          join public.leagues l on l.id = m.league_id
          where m.status != 'incomplete' or not l.is_simulate or l.season_status = 'Completed'
        )
        """
    )
    latest_runs: dict[str, dict[str, Any] | None] = {}
    for lg in db.fetch_all(
        "select id, footystats_name, type, division, is_league, latest_season_id, sim_config, stage_tables from public.leagues where is_simulate and season_status != 'Completed' and latest_season_id is not null"
    ):
        ltype = str(lg["type"])
        if ltype not in latest_runs:
            latest_runs[ltype] = db.fetch_one("select id, rho from public.solver_runs where team_type = %s order by as_of desc limit 1", (ltype,))
        run = latest_runs[ltype]
        lr = run and db.fetch_one("select avg_goal, home_adv from public.league_ratings where run_id = %s and division = %s", (run["id"], lg["division"]))
        if not lr:
            continue

        t_rows = db.fetch_all(
            """
            select distinct t.id, t.solver_id, tr.offence, tr.defence, tr.rating_linear from public.matches m
            join public.teams t on t.id in (m.home_team_id, m.away_team_id)
            join public.team_ratings tr on tr.solver_id = t.solver_id and tr.team_type = t.type and tr.run_id = %s
            where m.season_id = %s
            """,
            (run["id"], lg["latest_season_id"]),
        )
        m_rows = db.fetch_all(
            "select id, round_id, home_team_id, away_team_id, home_goals, away_goals, is_neutral from public.matches where season_id = %s order by kickoff_at, id",
            (lg["latest_season_id"],),
        )
        if not t_rows or not m_rows:
            continue

        ratings_by_id = {int(r["id"]): float(r["rating_linear"]) for r in t_rows}
        sim_teams = [SimTeam(int(r["id"]), float(r["offence"]), float(r["defence"])) for r in t_rows]
        importance_rows: list[SimMatchImportance] = []
        if lg["is_league"]:
            cfg = LEAGUE_SIM_DEFAULTS.get(str(lg["footystats_name"]), lg.get("sim_config") or {"top_spots": 4, "relegation_spots": 3})
            if cfg != lg.get("sim_config"):
                db.execute("update public.leagues set sim_config = %s where id = %s", (cfg, int(lg["id"])))
            outs = simulate_league(
                sim_teams, [_to_sim_match(m) for m in m_rows], float(lr["avg_goal"]), float(lr["home_adv"]), float(run["rho"]),
                n_sims=n_sims,
                split_size=int(cfg["split_size"]) if cfg.get("split_size") else None,
                promo_playoff=str(cfg["promo_playoff"]) if cfg.get("promo_playoff") else None,
                top_spots=int(cfg.get("top_spots") or 0),
                playoff_spots=int(cfg.get("playoff_spots") or 0),
                relegation_spots=int(cfg.get("relegation_spots") or 0),
                rel_playoff_spots=int(cfg.get("rel_playoff_spots") or 0),
                importance_out=importance_rows,
            )
            round_cols, pos_count = [], len(sim_teams)
        else:
            raw_cup_cfg = CUP_SIM_DEFAULTS.get(str(lg["footystats_name"]))
            if raw_cup_cfg is not None:
                if raw_cup_cfg != lg.get("sim_config"):
                    db.execute("update public.leagues set sim_config = %s where id = %s", (raw_cup_cfg, int(lg["id"])))
                cup_cfg = CupSimConfig.model_validate(raw_cup_cfg)
            else:
                cup_cfg = CupSimConfig.model_validate(lg.get("sim_config") or {})

            selected = _select_cup_stages(lg.get("stage_tables") or [], m_rows, cup_cfg)
            if selected is None:
                continue
            groups_map, stage_ms, ko_ms, ko_name = selected
            round_cols, outs = simulate_cup(
                sim_teams, stage_ms, groups_map, float(lr["avg_goal"]), float(lr["home_adv"]), float(run["rho"]),
                n_sims=n_sims, ko_matches=ko_ms, ko_round_name=ko_name,
                cup_format=cup_cfg.format,
                qualify_per_group=cup_cfg.qualify_per_group,
                two_legs_rounds=cup_cfg.two_legs_rounds,
                neutral_rounds=cup_cfg.neutral_rounds,
                ko_bracket=_resolve_cup_bracket(cup_cfg.bracket, t_rows),
                importance_out=importance_rows,
            )
            pos_count = 0
            if not outs:
                continue

        db.execute(
            """
            insert into public.simulations (league_id, rows, round_columns, position_count, updated_at)
            values (%s,%s,%s,%s,now())
            on conflict (league_id) do update set rows=excluded.rows, round_columns=excluded.round_columns, position_count=excluded.position_count, updated_at=now()
            """,
            (int(lg["id"]), [{**o.__dict__, "rating_linear": ratings_by_id.get(o.team_id)} for o in outs], round_cols, pos_count),
        )
        if importance_rows:
            db.executemany(
                """
                insert into public.match_importance (
                  match_id, max_drama, home_drama, away_drama, home_swing, away_swing,
                  home_target, away_target, home_probs, away_probs, updated_at
                )
                values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,now())
                on conflict (match_id) do update set
                  max_drama=excluded.max_drama, home_drama=excluded.home_drama, away_drama=excluded.away_drama,
                  home_swing=excluded.home_swing, away_swing=excluded.away_swing,
                  home_target=excluded.home_target, away_target=excluded.away_target,
                  home_probs=excluded.home_probs, away_probs=excluded.away_probs, updated_at=now()
                """,
                [
                    (
                        r.match_id,
                        r.max_drama,
                        r.home.drama if r.home else 0.0,
                        r.away.drama if r.away else 0.0,
                        r.home.swing if r.home else 0.0,
                        r.away.swing if r.away else 0.0,
                        r.home.target if r.home else None,
                        r.away.target if r.away else None,
                        r.home.to_probs_dict() if r.home else None,
                        r.away.to_probs_dict() if r.away else None,
                    )
                    for r in importance_rows
                ],
            )
        logging.info("Simulated %s (%d teams, cup=%s, importance=%d)", lg["footystats_name"], len(outs), not lg["is_league"], len(importance_rows))


def _save_calibration(
    db: Database,
    samples: list[tuple[datetime, list[float], int]],
    now: datetime,
    scope: str = "all",
    meta_by_period: dict[str, dict[str, Any]] | None = None,
) -> None:
    for period, days in (("90d", 90), ("365d", 365), ("all", 3650)):
        sub = [x for x in samples if x[0] >= now - timedelta(days=days)]
        if not sub:
            continue
        s = evaluate_predictions(np.array([x[1] for x in sub], dtype=np.float64), np.array([x[2] for x in sub], dtype=np.int32))
        if scope.startswith("hkjc_"):
            prev = db.fetch_one(
                "select matches_count from public.calibration_metrics where period = %s and scope = %s",
                (period, scope),
            )
            if prev and int(prev["matches_count"]) > s.matches_count * 2:
                continue
        meta = (meta_by_period or {}).get(period)
        db.execute(
            """
            insert into public.calibration_metrics (period, scope, matches_count, log_loss, rps, brier_score, accuracy, bins, meta, updated_at)
            values (%s,%s,%s,%s,%s,%s,%s,%s,%s,now())
            on conflict (period, scope) do update set
              matches_count=excluded.matches_count, log_loss=excluded.log_loss, rps=excluded.rps,
              brier_score=excluded.brier_score, accuracy=excluded.accuracy, bins=excluded.bins,
              meta=excluded.meta, updated_at=now()
            """,
            (period, scope, s.matches_count, s.log_loss, s.rps, s.brier_score, s.accuracy, [b.__dict__ for b in s.bins], meta),
        )


def _summarize_backtest_rows(rows: list[dict[str, Any]], now: datetime) -> dict[str, dict[str, Any]]:
    meta_by_period: dict[str, dict[str, Any]] = {}
    for period, days in (("90d", 90), ("365d", 365), ("all", 3650)):
        sub = [r for r in rows if r["kickoff_at"] >= now - timedelta(days=days)]
        if not sub:
            continue
        p_mod = np.array([[r["prob_home"], r["prob_draw"], r["prob_away"]] for r in sub], dtype=np.float64)
        p_mkt = np.array([r["mkt_probs"] for r in sub], dtype=np.float64)
        y = np.array([r["outcome"] for r in sub], dtype=np.int32)

        best_w, best_ll = 0.0, 999.0
        for w in np.linspace(0.0, 1.0, 21):
            ll = evaluate_predictions(w * p_mod + (1.0 - w) * p_mkt, y).log_loss
            if ll < best_ll:
                best_ll, best_w = ll, float(w)

        had_overrounds = [r["had_overround"] for r in sub if r["had_overround"] is not None]
        hdc_overrounds = [r["hdc_overround"] for r in sub if r["hdc_overround"] is not None]

        buckets: dict[str, list[tuple[float, float]]] = {
            "had_all": [],
            "had_low_div": [],
            "hdc_all": [],
            "hdc_low_div": [],
        }
        for r in sub:
            hg, ag = int(r["home_goals"]), int(r["away_goals"])
            for pick in _collect_picks(0, "HAD", None, [("H", r["prob_home"], r["had_h"]), ("D", r["prob_draw"], r["had_d"]), ("A", r["prob_away"], r["had_a"])]):
                prof = settle_had(hg, ag, pick[2], pick[5])
                buckets["had_all"].append((prof, pick[7]))
                if not pick[11]:
                    buckets["had_low_div"].append((prof, pick[7]))
            if r["hdc_line"] and r["hdc_h"] and r["hdc_a"]:
                ah_h, _, ah_a = match_probs(float(r["home_exp"]), float(r["away_exp"]), str(r["hdc_line"]), float(r["rho"]))
                if (non_push := ah_h + ah_a) > 0:
                    for pick in _collect_picks(0, "HDC", str(r["hdc_line"]), [("H", ah_h / non_push, r["hdc_h"]), ("A", ah_a / non_push, r["hdc_a"])]):
                        prof = settle_hdc(hg, ag, str(r["hdc_line"]), pick[2], pick[5])
                        buckets["hdc_all"].append((prof, pick[7]))
                        if not pick[11]:
                            buckets["hdc_low_div"].append((prof, pick[7]))

        def _agg(items: list[tuple[float, float]]) -> dict[str, Any]:
            if not items:
                return {"n": 0, "flat_roi": None, "kelly_yield": None}
            profs = [p for p, _ in items]
            staked = sum(k for _, k in items)
            k_prof = sum(p * k for p, k in items)
            return {
                "n": len(items),
                "flat_roi": round(sum(profs) / len(profs), 4),
                "kelly_yield": round(k_prof / staked, 4) if staked > 0 else None,
            }

        meta_by_period[period] = {
            "overround_had": round(sum(had_overrounds) / len(had_overrounds), 4) if had_overrounds else None,
            "overround_hdc": round(sum(hdc_overrounds) / len(hdc_overrounds), 4) if hdc_overrounds else None,
            "blend_weight": round(best_w, 2),
            "blend_log_loss": round(best_ll, 6),
            "backtest": {k: _agg(v) for k, v in buckets.items()},
        }
    return meta_by_period


def run_calibrate(db: Database) -> None:
    now = datetime.now(timezone.utc)
    rows = db.fetch_all(
        """
        select m.kickoff_at, p.prob_home, p.prob_draw, p.prob_away, m.home_goals, m.away_goals
        from public.match_predictions p join public.matches m on m.id = p.match_id
        where p.is_prematch and m.status = 'complete' and m.home_goals is not null and m.away_goals is not null
        """
    )
    samples = [(r["kickoff_at"], [r["prob_home"], r["prob_draw"], r["prob_away"]], match_outcome(r["home_goals"], r["away_goals"])) for r in rows]
    _save_calibration(db, samples, now, scope="all")

    hkjc_rows = db.fetch_all(
        """
        select m.kickoff_at, m.home_goals, m.away_goals,
               p.home_exp, p.away_exp, p.prob_home, p.prob_draw, p.prob_away,
               coalesce(sr.rho, %s) as rho,
               o.had_h, o.had_d, o.had_a, o.hdc_line, o.hdc_h, o.hdc_a
        from public.match_predictions p
        join public.matches m on m.id = p.match_id
        left join public.solver_runs sr on sr.id = p.run_id
        join lateral (
          select had_h, had_d, had_a, hdc_line, hdc_h, hdc_a
          from public.hkjc_odds
          where match_id = m.id and is_prematch_close
            and had_h > 1 and had_d > 1 and had_a > 1
          order by abs(extract(epoch from (kickoff_at - m.kickoff_at))) asc, updated_at desc
          limit 1
        ) o on true
        where p.is_prematch and m.status = 'complete' and m.home_goals is not null and m.away_goals is not null
        """,
        (DEFAULT_RHO,),
    )
    enriched = []
    for r in hkjc_rows:
        mkt_p, had_ov = devig_probs([r["had_h"], r["had_d"], r["had_a"]])
        if had_ov is None or any(x is None for x in mkt_p):
            continue
        _, hdc_ov = devig_probs([r["hdc_h"], r["hdc_a"]])
        enriched.append({
            **r,
            "outcome": match_outcome(int(r["home_goals"]), int(r["away_goals"])),
            "mkt_probs": [float(x) for x in mkt_p],
            "had_overround": had_ov,
            "hdc_overround": hdc_ov,
        })
    if enriched:
        mod_samples = [(r["kickoff_at"], [r["prob_home"], r["prob_draw"], r["prob_away"]], r["outcome"]) for r in enriched]
        mkt_samples = [(r["kickoff_at"], r["mkt_probs"], r["outcome"]) for r in enriched]
        meta_by_period = _summarize_backtest_rows(enriched, now)
        _save_calibration(db, mod_samples, now, scope="hkjc_model")
        _save_calibration(db, mkt_samples, now, scope="hkjc_market", meta_by_period=meta_by_period)


def run_tune(db: Database, team_type: TeamType) -> None:
    now = datetime.now(timezone.utc)
    _, current = _active_params(db, team_type)
    matches, teams = _load_inputs(db, team_type)
    min_tm, min_br = SOLVER_THRESHOLDS[team_type]
    outcome = tune_hyperparameters(
        matches, teams, current, [now - timedelta(days=30 * k) for k in range(12, 0, -1)],
        min_team_matches=min_tm, min_league_bridges=min_br,
    )
    logging.info("Tune %s: current=%.5f best=%.5f promote=%s params=%s", team_type, outcome.current_metrics.log_loss, outcome.best_metrics.log_loss, outcome.should_promote, outcome.best_params.model_dump())
    if outcome.should_promote:
        db.execute("update public.model_config set is_active = false where team_type = %s and is_active", (team_type,))
        db.execute(
            "insert into public.model_config (team_type, params, val_log_loss, val_rps, val_brier, is_active) values (%s,%s,%s,%s,%s,true)",
            (team_type, outcome.best_params.model_dump(), outcome.best_metrics.log_loss, outcome.best_metrics.rps, outcome.best_metrics.brier_score),
        )


def run_backfill_calibration(db: Database, months: int = 36, overwrite: bool = False) -> None:
    now = datetime.now(timezone.utc)
    cutoffs = [now - timedelta(days=30 * k) for k in range(months, 0, -1)]
    samples: list[tuple[datetime, list[float], int]] = []
    preds: list[tuple] = []
    for team_type in ("Club", "International"):
        config_id, params = _active_params(db, team_type)
        matches, teams = _load_inputs(db, team_type)
        min_tm, min_br = SOLVER_THRESHOLDS[team_type]
        rated_ids = {str(r["solver_id"]) for r in db.fetch_all("select distinct solver_id from public.teams where type = %s and in_team_rating", (team_type,))}
        existing_dates = [r["as_of"] for r in db.fetch_all("select as_of from public.solver_runs where team_type = %s", (team_type,))]
        for c, fit, scored in iter_walk_forward(
            matches, teams, cutoffs, params, min_train=30, min_team_matches=min_tm, min_league_bridges=min_br,
        ):
            if not any(abs((d - c).total_seconds()) < 15 * 86400 for d in existing_dates):
                run_id = int(
                    db.fetch_one(
                        "insert into public.solver_runs (team_type, config_id, as_of, rho, converged) values (%s,%s,%s,%s,%s) returning id",
                        (team_type, config_id, c, fit.rho, fit.converged),
                    )["id"]
                )
                snap = [t for t in fit.teams if not rated_ids or t.id in rated_ids]
                ranked = sorted((t for t in snap if t.in_team_rating), key=lambda t: -t.rating_linear)
                rank_map = {t.id: i for i, t in enumerate(ranked, start=1)}
                db.executemany(
                    _INSERT_TEAM_RATINGS,
                    [(run_id, t.id, team_type, t.offence, t.defence, t.rating, t.rating_linear, rank_map.get(t.id)) for t in snap],
                )
                existing_dates.append(c)
            for m, he, ae, (ph, pd, pa) in scored:
                samples.append((m.kickoff_at, [ph, pd, pa], match_outcome(m.home_goals, m.away_goals)))
                preds.append((m.match_id, True, None, round(he, 3), round(ae, 3), round(ph, 4), round(pd, 4), round(pa, 4)))
    _save_calibration(db, samples, now)
    conflict_sql = (
        """on conflict (match_id, is_prematch) do update set
          home_exp=excluded.home_exp, away_exp=excluded.away_exp,
          prob_home=excluded.prob_home, prob_draw=excluded.prob_draw, prob_away=excluded.prob_away,
          updated_at=now()
        where public.match_predictions.run_id is null"""
        if overwrite
        else "on conflict (match_id, is_prematch) do nothing"
    )
    for i in range(0, len(preds), 2000):
        db.executemany(
            f"""
            insert into public.match_predictions (match_id, is_prematch, run_id, home_exp, away_exp, prob_home, prob_draw, prob_away, updated_at)
            values (%s,%s,%s,%s,%s,%s,%s,%s,now()) {conflict_sql}
            """,
            preds[i : i + 2000],
        )
    logging.info("Backfilled %dm walk-forward calibration + history: %d matches saved (overwrite=%s)", months, len(preds), overwrite)

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Sequence

import numpy as np

from football.model.probs import MAX_GOALS, expected_goals, sample_scorelines, score_cdf


@dataclass(frozen=True)
class SimTeam:
    team_id: int
    offence: float
    defence: float
    group: str | None = None
    correction: float = 0.0


@dataclass(frozen=True)
class SimMatch:
    home_id: int
    away_id: int
    home_goals: int | None = None
    away_goals: int | None = None
    is_neutral: bool = False


@dataclass(frozen=True)
class SimTeamOutput:
    team_id: int
    group: str | None
    projected_points: float
    projected_gd: float
    positions: dict[str, float] = field(default_factory=dict)
    rounds: dict[str, float] = field(default_factory=dict)


def _apply_match_results(pts: np.ndarray, gd: np.ndarray, gf: np.ndarray, hi: int | np.ndarray, ai: int | np.ndarray, hg: np.ndarray, ag: np.ndarray, sim_idx: np.ndarray | slice = slice(None)) -> None:
    pts[hi, sim_idx] += (hg > ag) * 3.0 + (hg == ag) * 1.0
    pts[ai, sim_idx] += (ag > hg) * 3.0 + (hg == ag) * 1.0
    gd[hi, sim_idx] += hg - ag
    gd[ai, sim_idx] += ag - hg
    gf[hi, sim_idx] += hg
    gf[ai, sim_idx] += ag


def _rank_table(pts: np.ndarray, gd: np.ndarray, gf: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    n_teams, n_sims = pts.shape
    order = np.argsort(-(pts * 1e6 + gd * 1e3 + gf + rng.random((n_teams, n_sims)) * 1e-6), axis=0)
    ranks = np.empty_like(order)
    ranks[order, np.arange(n_sims)] = np.arange(n_teams)[:, None]
    return ranks


def _simulate_table(
    ordered_ids: Sequence[int],
    team_map: dict[int, SimTeam],
    matches: Sequence[SimMatch],
    avg_goal: float,
    home_adv: float,
    rho: float,
    n_sims: int,
    rng: np.random.Generator,
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    team_idx = {tid: i for i, tid in enumerate(ordered_ids)}
    n = len(ordered_ids)
    pts, gd, gf = np.zeros((n, n_sims)), np.zeros((n, n_sims)), np.zeros((n, n_sims))
    for i, tid in enumerate(ordered_ids):
        if team_map[tid].correction:
            pts[i] += team_map[tid].correction
    for m in matches:
        if m.home_id not in team_idx or m.away_id not in team_idx:
            continue
        if m.home_goals is not None and m.away_goals is not None:
            hg, ag = np.full(n_sims, m.home_goals, dtype=np.int32), np.full(n_sims, m.away_goals, dtype=np.int32)
        else:
            ht, at = team_map[m.home_id], team_map[m.away_id]
            he, ae = expected_goals(avg_goal, home_adv, ht.offence, ht.defence, at.offence, at.defence, m.is_neutral)
            hg, ag = sample_scorelines(he, ae, rho, n_sims, rng)
        _apply_match_results(pts, gd, gf, team_idx[m.home_id], team_idx[m.away_id], hg, ag)
    return pts, gd, gf


def _simulate_knockout_tie(
    team_a: np.ndarray, team_b: np.ndarray, team_map: dict[int, SimTeam],
    avg_goal: float, home_adv: float, rho: float, two_legs: bool, is_neutral: bool, rng: np.random.Generator,
) -> np.ndarray:
    winners = np.empty(len(team_a), dtype=np.int64)
    pairs, inv = np.unique(np.stack([team_a, team_b], axis=1), axis=0, return_inverse=True)
    for idx, (id_a, id_b) in enumerate(pairs):
        mask = inv == idx
        cnt = int(mask.sum())
        ta, tb = team_map[int(id_a)], team_map[int(id_b)]
        he1, ae1 = expected_goals(avg_goal, home_adv, ta.offence, ta.defence, tb.offence, tb.defence, is_neutral)
        ga, gb = sample_scorelines(he1, ae1, rho, cnt, rng)
        if two_legs:
            he2, ae2 = expected_goals(avg_goal, home_adv, tb.offence, tb.defence, ta.offence, ta.defence, False)
            gb2, ga2 = sample_scorelines(he2, ae2, rho, cnt, rng)
            ga, gb = ga + ga2, gb + gb2
        draw = ga == gb
        if np.any(draw):
            he_et, ae_et = expected_goals(avg_goal, home_adv, ta.offence, ta.defence, tb.offence, tb.defence, True)
            ega, egb = sample_scorelines(he_et / 3.0, ae_et / 3.0, rho, int(draw.sum()), rng)
            ga[draw] += ega
            gb[draw] += egb
        a_wins = ga > gb
        still = ga == gb
        if np.any(still):
            a_wins[still] = rng.random(int(still.sum())) < 0.5
        winners[mask] = np.where(a_wins, id_a, id_b)
    return winners


def _run_knockout(
    seeds: list[np.ndarray],
    team_map: dict[int, SimTeam],
    avg_goal: float,
    home_adv: float,
    rho: float,
    rng: np.random.Generator,
    round_names: Sequence[str] | None = None,
    two_legs_rounds: set[str] | None = None,
) -> tuple[list[str], dict[int, dict[str, float]]]:
    default_names = {32: "r32", 16: "r16", 8: "qf", 4: "sf", 2: "final"}
    cols, probs, cur, r_idx = [], {tid: {} for tid in team_map}, seeds, 0
    while len(cur) >= 2:
        r_name = round_names[r_idx] if round_names else default_names.get(len(cur), f"r{len(cur)}")
        cols.append(r_name)
        is_final = len(cur) == 2
        two_legs = (r_name in two_legs_rounds) if two_legs_rounds is not None else (not is_final)
        nxt = []
        for i in range(0, len(cur), 2):
            ta, tb = cur[i], cur[i + 1]
            for arr in (ta, tb):
                vals, cnts = np.unique(arr, return_counts=True)
                for tid, cnt in zip(vals, cnts):
                    probs[int(tid)][r_name] = probs[int(tid)].get(r_name, 0.0) + float(cnt) / len(arr)
            nxt.append(_simulate_knockout_tie(ta, tb, team_map, avg_goal, home_adv, rho, two_legs, is_final, rng))
        cur, r_idx = nxt, r_idx + 1
    cols.append("winner")
    vals, cnts = np.unique(cur[0], return_counts=True)
    for tid, cnt in zip(vals, cnts):
        probs[int(tid)]["winner"] = round(float(cnt) / len(cur[0]), 4)
    return cols, {tid: {k: round(v, 4) for k, v in d.items() if v > 0} for tid, d in probs.items()}


def simulate_league(
    teams: Sequence[SimTeam], matches: Sequence[SimMatch], avg_goal: float, home_adv: float, rho: float,
    n_sims: int = 10_000, seed: int = 42, split_size: int | None = None, promo_playoff: str | None = None,
) -> list[SimTeamOutput]:
    rng = np.random.default_rng(seed)
    ordered = [t.team_id for t in teams]
    team_map = {t.team_id: t for t in teams}
    pts, gd, gf = _simulate_table(ordered, team_map, matches, avg_goal, home_adv, rho, n_sims, rng)

    if split_size and 0 < split_size < len(teams):
        cols = MAX_GOALS + 1
        cdfs = np.empty((len(teams), len(teams), cols * cols))
        for i, ht in enumerate(teams):
            for j, at in enumerate(teams):
                if i != j:
                    he, ae = expected_goals(avg_goal, home_adv, ht.offence, ht.defence, at.offence, at.defence)
                    cdfs[i, j] = score_cdf(he, ae, rho)
        orders, sim_idx = np.argsort(_rank_table(pts, gd, gf, rng), axis=0), np.arange(n_sims)
        for half in (orders[:split_size], orders[split_size:]):
            for a_pos in range(half.shape[0]):
                for b_pos in range(a_pos + 1, half.shape[0]):
                    hi, ai = half[a_pos], half[b_pos]
                    picks = (cdfs[hi, ai] < rng.random(n_sims)[:, None]).sum(axis=1)
                    _apply_match_results(pts, gd, gf, hi, ai, picks // cols, picks % cols, sim_idx)

    group_names = sorted({t.group for t in teams if t.group})
    buckets = [[i for i, t in enumerate(teams) if t.group == g] for g in group_names] if group_names else [list(range(len(teams)))]
    pos_probs: list[dict[str, float]] = [{} for _ in teams]
    extra_rounds: dict[int, dict[str, float]] = {}
    for bucket in buckets:
        ranks = _rank_table(pts[bucket], gd[bucket], gf[bucket], rng)
        for li, gi in enumerate(bucket):
            pos_probs[gi] = {f"_{p + 1}": round(v, 4) for p in range(len(bucket)) if (v := float(np.mean(ranks[li] == p))) > 0}
        if promo_playoff == "efl6" and len(bucket) >= 8:
            ord_ids = np.empty_like(ranks)
            ord_ids[ranks, np.arange(n_sims)] = np.array([ordered[i] for i in bucket], dtype=np.int64)[:, None]
            w58 = _simulate_knockout_tie(ord_ids[4], ord_ids[7], team_map, avg_goal, home_adv, rho, False, False, rng)
            w67 = _simulate_knockout_tie(ord_ids[5], ord_ids[6], team_map, avg_goal, home_adv, rho, False, False, rng)
            sf1 = _simulate_knockout_tie(ord_ids[2], w67, team_map, avg_goal, home_adv, rho, True, False, rng)
            sf2 = _simulate_knockout_tie(ord_ids[3], w58, team_map, avg_goal, home_adv, rho, True, False, rng)
            po_win = _simulate_knockout_tie(sf1, sf2, team_map, avg_goal, home_adv, rho, False, True, rng)
            promoted = np.concatenate([ord_ids[0], ord_ids[1], po_win])
            vals, cnts = np.unique(promoted, return_counts=True)
            for tid, cnt in zip(vals, cnts):
                extra_rounds[int(tid)] = {"promoted": round(float(cnt) / n_sims, 4)}

    return [
        SimTeamOutput(t.team_id, t.group, round(float(pts[i].mean()), 1), round(float(gd[i].mean()), 1), pos_probs[i], extra_rounds.get(t.team_id, {}))
        for i, t in enumerate(teams)
    ]


def simulate_knockout_bracket(
    teams: Sequence[SimTeam], initial_pairs: Sequence[tuple[int, int]], round_names: Sequence[str],
    avg_goal: float, home_adv: float, rho: float, two_legs_rounds: set[str] | None = None, n_sims: int = 10_000, seed: int = 42,
) -> dict[int, dict[str, float]]:
    seeds = [np.full(n_sims, tid, dtype=np.int64) for pair in initial_pairs for tid in pair]
    _, probs = _run_knockout(seeds, {t.team_id: t for t in teams}, avg_goal, home_adv, rho, np.random.default_rng(seed), round_names, two_legs_rounds or set())
    return probs


def simulate_cup(
    teams: Sequence[SimTeam], matches: Sequence[SimMatch], groups_map: list[tuple[str, list[int]]],
    avg_goal: float, home_adv: float, rho: float, n_sims: int = 10_000, seed: int = 42,
) -> tuple[list[str], list[SimTeamOutput]]:
    rng = np.random.default_rng(seed)
    team_map = {t.team_id: t for t in teams}
    ordered = [tid for _, tids in groups_map for tid in tids if tid in team_map]
    if len(ordered) < 4:
        return [], []
    team_idx = {tid: i for i, tid in enumerate(ordered)}
    pts, gd, gf = _simulate_table(ordered, team_map, matches, avg_goal, home_adv, rho, n_sims, rng)

    group_orders: list[np.ndarray] = []
    for _, tids in groups_map:
        idxs = [team_idx[tid] for tid in tids if tid in team_idx]
        if not idxs:
            continue
        ranks = _rank_table(pts[idxs], gd[idxs], gf[idxs], rng)
        ord_pos = np.empty_like(ranks)
        ord_pos[ranks, np.arange(n_sims)] = np.array([ordered[i] for i in idxs], dtype=np.int64)[:, None]
        group_orders.append(ord_pos)

    extra_cols, extra_probs = [], {tid: {} for tid in ordered}
    if len(group_orders) == 1 and group_orders[0].shape[0] >= 24:
        ord0, extra_cols = group_orders[0], ["playoff"]
        for pos in range(8, 24):
            vals, cnts = np.unique(ord0[pos], return_counts=True)
            for tid, cnt in zip(vals, cnts):
                extra_probs[int(tid)]["playoff"] = extra_probs[int(tid)].get("playoff", 0.0) + float(cnt) / n_sims
        po = [_simulate_knockout_tie(ord0[8 + k], ord0[23 - k], team_map, avg_goal, home_adv, rho, True, False, rng) for k in range(8)]
        seeds = [x for pair in zip([ord0[k] for k in range(8)], po) for x in pair]
    elif len(group_orders) == 2 and all(g.shape[0] >= 8 for g in group_orders):
        seeds = [x for g in group_orders for k in range(4) for x in (g[k], g[7 - k])]
    else:
        top_k = 2 if all(g.shape[0] >= 2 for g in group_orders) else 1
        qual = [g[p] for p in range(top_k) for g in group_orders]
        pow2 = 1 << (len(qual).bit_length() - 1)
        seeds = [x for pair in zip(qual[: pow2 // 2], reversed(qual[pow2 // 2 : pow2])) for x in pair]

    ko_cols, ko_probs = _run_knockout(seeds, team_map, avg_goal, home_adv, rho, rng)
    return extra_cols + ko_cols, [
        SimTeamOutput(tid, None, round(float(pts[i].mean()), 1), round(float(gd[i].mean()), 1),
                      rounds={**{k: round(v, 4) for k, v in extra_probs[tid].items() if v > 0}, **ko_probs.get(tid, {})})
        for i, tid in enumerate(ordered)
    ]

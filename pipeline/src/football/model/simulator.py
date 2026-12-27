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


def _apply_match_results(
    pts: np.ndarray,
    gd: np.ndarray,
    gf: np.ndarray,
    hi: int | np.ndarray,
    ai: int | np.ndarray,
    hg: np.ndarray,
    ag: np.ndarray,
    sim_idx: np.ndarray | slice = slice(None),
) -> None:
    pts[hi, sim_idx] += (hg > ag) * 3.0 + (hg == ag) * 1.0
    pts[ai, sim_idx] += (ag > hg) * 3.0 + (hg == ag) * 1.0
    gd[hi, sim_idx] += hg - ag
    gd[ai, sim_idx] += ag - hg
    gf[hi, sim_idx] += hg
    gf[ai, sim_idx] += ag


def _rank_table(pts: np.ndarray, gd: np.ndarray, gf: np.ndarray, rng: np.random.Generator) -> np.ndarray:
    n_teams, n_sims = pts.shape
    score = pts * 1e6 + gd * 1e3 + gf + rng.random((n_teams, n_sims)) * 1e-6
    order = np.argsort(-score, axis=0)
    ranks = np.empty_like(order)
    ranks[order, np.arange(n_sims)] = np.arange(n_teams)[:, None]
    return ranks


def _simulate_knockout_tie(
    team_a: np.ndarray,
    team_b: np.ndarray,
    team_map: dict[int, SimTeam],
    avg_goal: float,
    home_adv: float,
    rho: float,
    two_legs: bool,
    is_neutral: bool,
    rng: np.random.Generator,
) -> np.ndarray:
    winners = np.empty(len(team_a), dtype=np.int64)
    unique_pairs, inv = np.unique(np.stack([team_a, team_b], axis=1), axis=0, return_inverse=True)

    for idx, (id_a, id_b) in enumerate(unique_pairs):
        mask = inv == idx
        count = int(mask.sum())
        ta, tb = team_map[int(id_a)], team_map[int(id_b)]

        he1, ae1 = expected_goals(avg_goal, home_adv, ta.offence, ta.defence, tb.offence, tb.defence, is_neutral)
        ga, gb = sample_scorelines(he1, ae1, rho, count, rng)
        if two_legs:
            he2, ae2 = expected_goals(avg_goal, home_adv, tb.offence, tb.defence, ta.offence, ta.defence, False)
            gb2, ga2 = sample_scorelines(he2, ae2, rho, count, rng)
            ga, gb = ga + ga2, gb + gb2

        draw = ga == gb
        if np.any(draw):
            he_et, ae_et = expected_goals(avg_goal, home_adv, ta.offence, ta.defence, tb.offence, tb.defence, True)
            ega, egb = sample_scorelines(he_et / 3.0, ae_et / 3.0, rho, int(draw.sum()), rng)
            ga[draw] += ega
            gb[draw] += egb

        still_draw = ga == gb
        a_wins = ga > gb
        if np.any(still_draw):
            a_wins[still_draw] = rng.random(int(still_draw.sum())) < 0.5
        winners[mask] = np.where(a_wins, id_a, id_b)

    return winners


def simulate_league(
    teams: Sequence[SimTeam],
    matches: Sequence[SimMatch],
    avg_goal: float,
    home_adv: float,
    rho: float,
    n_sims: int = 10_000,
    seed: int = 42,
    split_size: int | None = None,
) -> list[SimTeamOutput]:
    rng = np.random.default_rng(seed)
    team_map = {t.team_id: t for t in teams}
    team_idx = {t.team_id: i for i, t in enumerate(teams)}
    n_teams = len(teams)

    pts = np.zeros((n_teams, n_sims), dtype=np.float64)
    gd = np.zeros((n_teams, n_sims), dtype=np.float64)
    gf = np.zeros((n_teams, n_sims), dtype=np.float64)
    for t in teams:
        if t.correction:
            pts[team_idx[t.team_id]] += t.correction

    for m in matches:
        if m.home_id not in team_idx or m.away_id not in team_idx:
            continue
        if m.home_goals is not None and m.away_goals is not None:
            hg = np.full(n_sims, m.home_goals, dtype=np.int32)
            ag = np.full(n_sims, m.away_goals, dtype=np.int32)
        else:
            ht, at = team_map[m.home_id], team_map[m.away_id]
            he, ae = expected_goals(avg_goal, home_adv, ht.offence, ht.defence, at.offence, at.defence, m.is_neutral)
            hg, ag = sample_scorelines(he, ae, rho, n_sims, rng)
        _apply_match_results(pts, gd, gf, team_idx[m.home_id], team_idx[m.away_id], hg, ag)

    if split_size and 0 < split_size < n_teams:
        cols = MAX_GOALS + 1
        cdfs = np.empty((n_teams, n_teams, cols * cols), dtype=np.float64)
        for i, ht in enumerate(teams):
            for j, at in enumerate(teams):
                if i != j:
                    he, ae = expected_goals(avg_goal, home_adv, ht.offence, ht.defence, at.offence, at.defence)
                    cdfs[i, j] = score_cdf(he, ae, rho)

        orders = np.argsort(_rank_table(pts, gd, gf, rng), axis=0)
        sim_idx = np.arange(n_sims)
        for half in (orders[:split_size], orders[split_size:]):
            for a_pos in range(half.shape[0]):
                for b_pos in range(a_pos + 1, half.shape[0]):
                    hi, ai = half[a_pos], half[b_pos]
                    picks = (cdfs[hi, ai] < rng.random(n_sims)[:, None]).sum(axis=1)
                    _apply_match_results(pts, gd, gf, hi, ai, picks // cols, picks % cols, sim_idx)

    group_names = sorted({t.group for t in teams if t.group})
    buckets = (
        [[i for i, t in enumerate(teams) if t.group == g] for g in group_names]
        if group_names
        else [list(range(n_teams))]
    )
    pos_probs: list[dict[str, float]] = [{} for _ in range(n_teams)]
    for bucket in buckets:
        ranks = _rank_table(pts[bucket], gd[bucket], gf[bucket], rng)
        for local_i, global_i in enumerate(bucket):
            pos_probs[global_i] = {
                f"_{pos + 1}": round(p, 4)
                for pos in range(len(bucket))
                if (p := float(np.mean(ranks[local_i] == pos))) > 0
            }

    return [
        SimTeamOutput(
            team_id=t.team_id,
            group=t.group,
            projected_points=round(float(pts[i].mean()), 1),
            projected_gd=round(float(gd[i].mean()), 1),
            positions=pos_probs[i],
        )
        for i, t in enumerate(teams)
    ]


def simulate_knockout_bracket(
    teams: Sequence[SimTeam],
    initial_pairs: Sequence[tuple[int, int]],
    round_names: Sequence[str],
    avg_goal: float,
    home_adv: float,
    rho: float,
    two_legs_rounds: set[str] | None = None,
    n_sims: int = 10_000,
    seed: int = 42,
) -> dict[int, dict[str, float]]:
    rng = np.random.default_rng(seed)
    team_map = {t.team_id: t for t in teams}
    two_legs = two_legs_rounds or set()
    counts: dict[int, dict[str, float]] = {t.team_id: {} for t in teams}
    bracket = [
        (np.full(n_sims, a, dtype=np.int64), np.full(n_sims, b, dtype=np.int64))
        for a, b in initial_pairs
    ]

    for r_idx, r_name in enumerate(round_names):
        is_final = r_idx == len(round_names) - 1
        next_teams: list[np.ndarray] = []
        for ta, tb in bracket:
            for tid in np.unique(np.concatenate([ta, tb])):
                counts[int(tid)][r_name] = counts[int(tid)].get(r_name, 0.0) + float(np.mean((ta == tid) | (tb == tid)))
            next_teams.append(
                _simulate_knockout_tie(ta, tb, team_map, avg_goal, home_adv, rho, r_name in two_legs, is_final, rng)
            )
        if is_final:
            for tid in np.unique(next_teams[0]):
                counts[int(tid)]["winner"] = round(float(np.mean(next_teams[0] == tid)), 4)
        else:
            bracket = [(next_teams[i], next_teams[i + 1]) for i in range(0, len(next_teams), 2)]

    return {tid: {k: round(v, 4) for k, v in rounds.items() if v > 0} for tid, rounds in counts.items()}


def _run_knockout_from_arrays(
    team_ids: list[np.ndarray],
    team_map: dict[int, SimTeam],
    avg_goal: float,
    home_adv: float,
    rho: float,
    rng: np.random.Generator,
    two_legs_before_final: bool = True,
) -> tuple[list[str], dict[int, dict[str, float]]]:
    n = len(team_ids)
    names_by_size = {32: "r32", 16: "r16", 8: "qf", 4: "sf", 2: "final"}
    round_cols: list[str] = []
    probs: dict[int, dict[str, float]] = {tid: {} for tid in team_map}
    cur = team_ids
    while len(cur) >= 2:
        r_name = names_by_size.get(len(cur), f"r{len(cur)}")
        round_cols.append(r_name)
        is_final = len(cur) == 2
        nxt: list[np.ndarray] = []
        for i in range(0, len(cur), 2):
            ta, tb = cur[i], cur[i + 1]
            for arr in (ta, tb):
                vals, cnts = np.unique(arr, return_counts=True)
                for tid, cnt in zip(vals, cnts):
                    probs[int(tid)][r_name] = probs[int(tid)].get(r_name, 0.0) + float(cnt) / len(arr)
            nxt.append(
                _simulate_knockout_tie(ta, tb, team_map, avg_goal, home_adv, rho, two_legs_before_final and not is_final, is_final, rng)
            )
        cur = nxt
    round_cols.append("winner")
    vals, cnts = np.unique(cur[0], return_counts=True)
    for tid, cnt in zip(vals, cnts):
        probs[int(tid)]["winner"] = round(float(cnt) / len(cur[0]), 4)
    return round_cols, {tid: {k: round(v, 4) for k, v in d.items() if v > 0} for tid, d in probs.items()}


def simulate_cup(
    teams: Sequence[SimTeam],
    matches: Sequence[SimMatch],
    groups_map: list[tuple[str, list[int]]],
    avg_goal: float,
    home_adv: float,
    rho: float,
    n_sims: int = 10_000,
    seed: int = 42,
) -> tuple[list[str], list[SimTeamOutput]]:
    rng = np.random.default_rng(seed)
    team_map = {t.team_id: t for t in teams}
    ordered_ids = [tid for _, tids in groups_map for tid in tids if tid in team_map]
    team_idx = {tid: i for i, tid in enumerate(ordered_ids)}
    n_teams = len(ordered_ids)
    if n_teams < 4:
        return [], []

    pts = np.zeros((n_teams, n_sims), dtype=np.float64)
    gd = np.zeros((n_teams, n_sims), dtype=np.float64)
    gf = np.zeros((n_teams, n_sims), dtype=np.float64)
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

    group_orders: list[np.ndarray] = []
    for _, tids in groups_map:
        idxs = [team_idx[tid] for tid in tids if tid in team_idx]
        if not idxs:
            continue
        ranks = _rank_table(pts[idxs], gd[idxs], gf[idxs], rng)
        arr_ids = np.array([ordered_ids[i] for i in idxs], dtype=np.int64)
        ord_by_pos = np.empty_like(ranks)
        ord_by_pos[ranks, np.arange(n_sims)] = arr_ids[:, None]
        group_orders.append(ord_by_pos)

    extra_cols: list[str] = []
    extra_probs: dict[int, dict[str, float]] = {tid: {} for tid in ordered_ids}
    if len(group_orders) == 1 and group_orders[0].shape[0] >= 24:
        ord0 = group_orders[0]
        extra_cols = ["playoff"]
        for pos in range(8, 24):
            vals, cnts = np.unique(ord0[pos], return_counts=True)
            for tid, cnt in zip(vals, cnts):
                extra_probs[int(tid)]["playoff"] = extra_probs[int(tid)].get("playoff", 0.0) + float(cnt) / n_sims
        po_winners = [
            _simulate_knockout_tie(ord0[8 + k], ord0[23 - k], team_map, avg_goal, home_adv, rho, True, False, rng)
            for k in range(8)
        ]
        r16_seeds = [x for pair in zip([ord0[k] for k in range(8)], po_winners) for x in pair]
    elif len(group_orders) == 2 and all(g.shape[0] >= 8 for g in group_orders):
        r16_seeds = []
        for g in group_orders:
            for k in range(4):
                r16_seeds.extend([g[k], g[7 - k]])
    else:
        top_k = 2 if all(g.shape[0] >= 2 for g in group_orders) else 1
        qual = [g[p] for p in range(top_k) for g in group_orders]
        pow2 = 1 << (len(qual).bit_length() - 1)
        qual = qual[:pow2]
        r16_seeds = [x for pair in zip(qual[: pow2 // 2], reversed(qual[pow2 // 2 :])) for x in pair]

    ko_cols, ko_probs = _run_knockout_from_arrays(r16_seeds, team_map, avg_goal, home_adv, rho, rng)
    cols = extra_cols + ko_cols
    outs = [
        SimTeamOutput(
            team_id=tid,
            group=None,
            projected_points=round(float(pts[i].mean()), 1),
            projected_gd=round(float(gd[i].mean()), 1),
            rounds={**{k: round(v, 4) for k, v in extra_probs[tid].items() if v > 0}, **ko_probs.get(tid, {})},
        )
        for i, tid in enumerate(ordered_ids)
    ]
    return cols, outs

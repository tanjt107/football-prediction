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
    match_id: int | None = None


@dataclass(frozen=True)
class TeamTargetImpact:
    target: str
    drama: float
    swing: float
    base: float
    home_win: float
    draw: float
    away_win: float

    def to_probs_dict(self) -> dict[str, float]:
        return {
            "base": self.base,
            "home_win": self.home_win,
            "draw": self.draw,
            "away_win": self.away_win,
        }


@dataclass(frozen=True)
class SimMatchImportance:
    match_id: int
    max_drama: float
    home: TeamTargetImpact | None
    away: TeamTargetImpact | None


@dataclass(frozen=True)
class SimTeamOutput:
    team_id: int
    group: str | None
    projected_points: float
    projected_gd: float
    positions: dict[str, float] = field(default_factory=dict)
    rounds: dict[str, float] = field(default_factory=dict)


def _apply_match_results(
    pts: np.ndarray, gd: np.ndarray, gf: np.ndarray,
    hi: int | np.ndarray, ai: int | np.ndarray,
    hg: int | np.ndarray, ag: int | np.ndarray,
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
    order = np.argsort(-(pts * 1e6 + gd * 1e3 + gf + rng.random((n_teams, n_sims)) * 1e-6), axis=0)
    ranks = np.empty_like(order)
    ranks[order, np.arange(n_sims)] = np.arange(n_teams)[:, None]
    return ranks


def _add_round_probs(probs: dict[int, dict[str, float]], arr: np.ndarray, key: str, denom: int) -> None:
    vals, cnts = np.unique(arr, return_counts=True)
    for tid, cnt in zip(vals, cnts):
        d = probs.setdefault(int(tid), {})
        d[key] = d.get(key, 0.0) + float(cnt) / denom


def _compute_team_impact(
    outcome: np.ndarray,
    is_home: bool,
    targets: Sequence[tuple[str, np.ndarray, int]],
) -> TeamTargetImpact | None:
    n_sims = len(outcome)
    if n_sims == 0 or not targets:
        return None
    min_samples = min(20, max(5, n_sims // 250))
    m_h = outcome == 1
    m_d = outcome == 0
    m_a = outcome == -1
    nh, nd, na = int(m_h.sum()), int(m_d.sum()), int(m_a.sum())
    ph, pd, pa = nh / n_sims, nd / n_sims, na / n_sims

    best: TeamTargetImpact | None = None
    for tname, arr, sign in targets:
        base = float(arr.mean())
        if base <= 0.0 or base >= 1.0:
            continue
        p_d = float(arr[m_d].mean()) if nd >= min_samples else base
        p_h = float(arr[m_h].mean()) if nh >= min_samples else p_d
        p_a = float(arr[m_a].mean()) if na >= min_samples else p_d

        team_sign = sign if is_home else -sign
        swing = max(0.0, team_sign * (p_h - p_a)) * 100.0
        if swing <= 0.0:
            continue
        exp_swing = (
            (ph * abs(p_h - base) if nh >= min_samples else 0.0)
            + (pd * abs(p_d - base) if nd >= min_samples else 0.0)
            + (pa * abs(p_a - base) if na >= min_samples else 0.0)
        )
        drama = min(100.0, 2.0 * exp_swing * 100.0)
        if drama <= 0.0:
            continue
        cand = TeamTargetImpact(
            target=tname,
            drama=round(drama, 1),
            swing=round(swing, 1),
            base=round(base, 4),
            home_win=round(p_h, 4),
            draw=round(p_d, 4),
            away_win=round(p_a, 4),
        )
        if best is None or (cand.drama, cand.swing) > (best.drama, best.swing):
            best = cand
    return best


def _simulate_table(
    ordered_ids: Sequence[int], team_map: dict[int, SimTeam], matches: Sequence[SimMatch],
    avg_goal: float, home_adv: float, rho: float, n_sims: int, rng: np.random.Generator,
    outcomes_out: list[tuple[SimMatch, np.ndarray]] | None = None,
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
            hg, ag = m.home_goals, m.away_goals
        else:
            ht, at = team_map[m.home_id], team_map[m.away_id]
            he, ae = expected_goals(avg_goal, home_adv, ht.offence, ht.defence, at.offence, at.defence, m.is_neutral)
            hg, ag = sample_scorelines(he, ae, rho, n_sims, rng)
            if outcomes_out is not None and m.match_id is not None:
                outcomes_out.append((m, np.where(hg > ag, 1, np.where(hg == ag, 0, -1)).astype(np.int8)))
        _apply_match_results(pts, gd, gf, team_idx[m.home_id], team_idx[m.away_id], hg, ag)
    return pts, gd, gf


def _resolve_tie(
    ga: np.ndarray, gb: np.ndarray, id_a: int, id_b: int, team_map: dict[int, SimTeam],
    avg_goal: float, home_adv: float, rho: float, rng: np.random.Generator,
) -> np.ndarray:
    draw = ga == gb
    if np.any(draw):
        ta, tb = team_map[id_a], team_map[id_b]
        he_et, ae_et = expected_goals(avg_goal, home_adv, ta.offence, ta.defence, tb.offence, tb.defence, True)
        ega, egb = sample_scorelines(he_et / 3.0, ae_et / 3.0, rho, int(draw.sum()), rng)
        ga = ga.copy()
        gb = gb.copy()
        ga[draw] += ega
        gb[draw] += egb
    a_wins = ga > gb
    still = ga == gb
    if np.any(still):
        a_wins[still] = rng.random(int(still.sum())) < 0.5
    return np.where(a_wins, id_a, id_b).astype(np.int64)


def _simulate_knockout_tie(
    team_a: np.ndarray, team_b: np.ndarray, team_map: dict[int, SimTeam],
    avg_goal: float, home_adv: float, rho: float, two_legs: bool, is_neutral: bool, rng: np.random.Generator,
) -> np.ndarray:
    winners = np.empty(len(team_a), dtype=np.int64)
    pairs, inv = np.unique(np.stack([team_a, team_b], axis=1), axis=0, return_inverse=True)
    for idx, (id_a, id_b) in enumerate(pairs):
        mask = inv == idx
        cnt = int(mask.sum())
        ia, ib = int(id_a), int(id_b)
        ta, tb = team_map[ia], team_map[ib]
        he1, ae1 = expected_goals(avg_goal, home_adv, ta.offence, ta.defence, tb.offence, tb.defence, is_neutral)
        ga, gb = sample_scorelines(he1, ae1, rho, cnt, rng)
        if two_legs:
            he2, ae2 = expected_goals(avg_goal, home_adv, tb.offence, tb.defence, ta.offence, ta.defence, False)
            gb2, ga2 = sample_scorelines(he2, ae2, rho, cnt, rng)
            ga, gb = ga + ga2, gb + gb2
        winners[mask] = _resolve_tie(ga, gb, ia, ib, team_map, avg_goal, home_adv, rho, rng)
    return winners


def _simulate_fixed_tie(
    id_a: int, id_b: int, legs: Sequence[SimMatch], team_map: dict[int, SimTeam],
    avg_goal: float, home_adv: float, rho: float, n_sims: int, rng: np.random.Generator,
    outcomes_out: list[tuple[SimMatch, np.ndarray]] | None = None,
) -> np.ndarray:
    ga, gb = np.zeros(n_sims, dtype=np.int32), np.zeros(n_sims, dtype=np.int32)
    for leg in legs:
        if leg.home_goals is not None and leg.away_goals is not None:
            hg, ag = leg.home_goals, leg.away_goals
        else:
            ht, at = team_map[leg.home_id], team_map[leg.away_id]
            he, ae = expected_goals(avg_goal, home_adv, ht.offence, ht.defence, at.offence, at.defence, leg.is_neutral)
            hg, ag = sample_scorelines(he, ae, rho, n_sims, rng)
            if outcomes_out is not None and leg.match_id is not None:
                outcomes_out.append((leg, np.where(hg > ag, 1, np.where(hg == ag, 0, -1)).astype(np.int8)))
        if leg.home_id == id_a:
            ga += hg
            gb += ag
        else:
            ga += ag
            gb += hg
    return _resolve_tie(ga, gb, id_a, id_b, team_map, avg_goal, home_adv, rho, rng)


def _run_knockout(
    seeds: list[np.ndarray], team_map: dict[int, SimTeam], avg_goal: float, home_adv: float, rho: float,
    rng: np.random.Generator, round_names: Sequence[str] | None = None,
    two_legs_rounds: set[str] | None = None, neutral_rounds: set[str] | None = None,
    round_arrays_out: dict[str, list[np.ndarray]] | None = None,
) -> tuple[list[str], dict[int, dict[str, float]]]:
    default_names = {32: "r32", 16: "r16", 8: "qf", 4: "sf", 2: "final"}
    cols, probs, cur, r_idx = [], {tid: {} for tid in team_map}, seeds, 0
    while len(cur) >= 2:
        r_name = round_names[r_idx] if round_names else default_names.get(len(cur), f"r{len(cur)}")
        cols.append(r_name)
        is_final = len(cur) == 2
        two_legs = (r_name in two_legs_rounds) if two_legs_rounds is not None else (not is_final)
        is_neutral = (r_name in neutral_rounds) if neutral_rounds is not None else is_final
        nxt = []
        for i in range(0, len(cur), 2):
            ta, tb = cur[i], cur[i + 1]
            _add_round_probs(probs, ta, r_name, len(ta))
            _add_round_probs(probs, tb, r_name, len(tb))
            if round_arrays_out is not None:
                round_arrays_out.setdefault(r_name, []).extend((ta, tb))
            nxt.append(_simulate_knockout_tie(ta, tb, team_map, avg_goal, home_adv, rho, two_legs, is_neutral, rng))
        cur, r_idx = nxt, r_idx + 1
    cols.append("winner")
    _add_round_probs(probs, cur[0], "winner", len(cur[0]))
    if round_arrays_out is not None:
        round_arrays_out.setdefault("winner", []).append(cur[0])
    return cols, {tid: {k: round(v, 4) for k, v in d.items() if v > 0} for tid, d in probs.items()}


def _swiss_r16_seeds(ord0: np.ndarray, po_winners: list[np.ndarray]) -> list[np.ndarray]:
    return [
        ord0[0], po_winners[7], ord0[7], po_winners[0],
        ord0[3], po_winners[4], ord0[4], po_winners[3],
        ord0[1], po_winners[6], ord0[6], po_winners[1],
        ord0[2], po_winners[5], ord0[5], po_winners[2],
    ]


def simulate_league(
    teams: Sequence[SimTeam], matches: Sequence[SimMatch], avg_goal: float, home_adv: float, rho: float,
    n_sims: int = 10_000, seed: int = 42, split_size: int | None = None, promo_playoff: str | None = None,
    *,
    top_spots: int = 4,
    playoff_spots: int = 0,
    relegation_spots: int = 3,
    rel_playoff_spots: int = 0,
    importance_out: list[SimMatchImportance] | None = None,
) -> list[SimTeamOutput]:
    rng = np.random.default_rng(seed)
    ordered = [t.team_id for t in teams]
    team_map = {t.team_id: t for t in teams}
    match_outcomes: list[tuple[SimMatch, np.ndarray]] | None = [] if importance_out is not None else None
    pts, gd, gf = _simulate_table(ordered, team_map, matches, avg_goal, home_adv, rho, n_sims, rng, outcomes_out=match_outcomes)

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
    team_targets: dict[int, list[tuple[str, np.ndarray, int]]] = {}
    for bucket in buckets:
        ranks = _rank_table(pts[bucket], gd[bucket], gf[bucket], rng)
        m = len(bucket)
        for li, gi in enumerate(bucket):
            pos_probs[gi] = {f"_{p + 1}": round(v, 4) for p in range(m) if (v := float(np.mean(ranks[li] == p))) > 0}
        po_arrays: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None
        if promo_playoff == "efl6" and m >= 8:
            ord_ids = np.empty_like(ranks)
            ord_ids[ranks, np.arange(n_sims)] = np.array([ordered[i] for i in bucket], dtype=np.int64)[:, None]
            w58 = _simulate_knockout_tie(ord_ids[4], ord_ids[7], team_map, avg_goal, home_adv, rho, False, False, rng)
            w67 = _simulate_knockout_tie(ord_ids[5], ord_ids[6], team_map, avg_goal, home_adv, rho, False, False, rng)
            sf1 = _simulate_knockout_tie(ord_ids[2], w67, team_map, avg_goal, home_adv, rho, True, False, rng)
            sf2 = _simulate_knockout_tie(ord_ids[3], w58, team_map, avg_goal, home_adv, rho, True, False, rng)
            po_win = _simulate_knockout_tie(sf1, sf2, team_map, avg_goal, home_adv, rho, False, True, rng)
            _add_round_probs(extra_rounds, np.concatenate([ord_ids[0], ord_ids[1], po_win]), "promoted", n_sims)
            po_arrays = (ord_ids[0], ord_ids[1], po_win)
        if importance_out is not None:
            for li, gi in enumerate(bucket):
                tid = ordered[gi]
                r = ranks[li]
                t_list: list[tuple[str, np.ndarray, int]] = [("title", r == 0, +1)]
                if top_spots > 1 and top_spots < m:
                    t_list.append((f"top:{top_spots}", r < top_spots, +1))
                if po_arrays is not None:
                    p0, p1, pw = po_arrays
                    t_list.append(("promoted", (p0 == tid) | (p1 == tid) | (pw == tid), +1))
                if playoff_spots > 0 and top_spots + playoff_spots < m:
                    t_list.append(("playoff", r < top_spots + playoff_spots, +1))
                if rel_playoff_spots > 0 and relegation_spots + rel_playoff_spots < m:
                    t_list.append(("rel_playoff", r >= m - relegation_spots - rel_playoff_spots, -1))
                if relegation_spots > 0 and relegation_spots < m:
                    t_list.append(("relegation", r >= m - relegation_spots, -1))
                team_targets[tid] = t_list

    if importance_out is not None and match_outcomes:
        for m, out in match_outcomes:
            assert m.match_id is not None
            h_imp = _compute_team_impact(out, True, team_targets.get(m.home_id, ()))
            a_imp = _compute_team_impact(out, False, team_targets.get(m.away_id, ()))
            max_d = max(h_imp.drama if h_imp else 0.0, a_imp.drama if a_imp else 0.0)
            importance_out.append(SimMatchImportance(m.match_id, max_d, h_imp, a_imp))

    return [
        SimTeamOutput(
            t.team_id, t.group, round(float(pts[i].mean()), 1), round(float(gd[i].mean()), 1),
            pos_probs[i], {k: round(v, 4) for k, v in extra_rounds.get(t.team_id, {}).items()},
        )
        for i, t in enumerate(teams)
    ]


def simulate_knockout_bracket(
    teams: Sequence[SimTeam], initial_pairs: Sequence[tuple[int, int]], round_names: Sequence[str],
    avg_goal: float, home_adv: float, rho: float, two_legs_rounds: set[str] | None = None, n_sims: int = 10_000, seed: int = 42,
) -> dict[int, dict[str, float]]:
    seeds = [np.full(n_sims, tid, dtype=np.int64) for pair in initial_pairs for tid in pair]
    _, probs = _run_knockout(seeds, {t.team_id: t for t in teams}, avg_goal, home_adv, rho, np.random.default_rng(seed), round_names, two_legs_rounds or set())
    return probs


_ROUND_ALIASES: dict[str, str] = {
    "play-off": "playoff",
    "play-offs": "playoff",
    "playoffs": "playoff",
    "round of 32": "r32",
    "16th finals": "r32",
    "round of 16": "r16",
    "8th finals": "r16",
    "quarter-finals": "qf",
    "quarter finals": "qf",
    "quarterfinal": "qf",
    "quarterfinals": "qf",
    "semi-finals": "sf",
    "semi finals": "sf",
    "semifinal": "sf",
    "semifinals": "sf",
    "finals": "final",
}


def normalize_round_key(name: str) -> str:
    low = name.strip().lower()
    return _ROUND_ALIASES.get(low, low)


def simulate_cup(
    teams: Sequence[SimTeam], matches: Sequence[SimMatch], groups_map: list[tuple[str, list[int]]],
    avg_goal: float, home_adv: float, rho: float, n_sims: int = 10_000, seed: int = 42,
    ko_matches: Sequence[SimMatch] | None = None, ko_round_name: str | None = None,
    *,
    cup_format: str | None = None,
    qualify_per_group: int | None = None,
    two_legs_rounds: Sequence[str] | set[str] | None = None,
    neutral_rounds: Sequence[str] | set[str] | None = None,
    ko_bracket: dict[str, list[tuple[int, int]]] | None = None,
    importance_out: list[SimMatchImportance] | None = None,
) -> tuple[list[str], list[SimTeamOutput]]:
    rng = np.random.default_rng(seed)
    team_map = {t.team_id: t for t in teams}
    ordered = [tid for _, tids in groups_map for tid in tids if tid in team_map]
    if len(ordered) < 4:
        return [], []
    team_idx = {tid: i for i, tid in enumerate(ordered)}
    stage_outcomes: list[tuple[SimMatch, np.ndarray]] | None = [] if importance_out is not None else None
    ko_outcomes: list[tuple[SimMatch, np.ndarray]] | None = [] if importance_out is not None else None
    pts, gd, gf = _simulate_table(ordered, team_map, matches, avg_goal, home_adv, rho, n_sims, rng, outcomes_out=stage_outcomes)

    group_orders: list[np.ndarray] = []
    team_rank_in_group: dict[int, np.ndarray] = {}
    for _, tids in groups_map:
        idxs = [team_idx[tid] for tid in tids if tid in team_idx]
        if not idxs:
            continue
        ranks = _rank_table(pts[idxs], gd[idxs], gf[idxs], rng)
        if importance_out is not None:
            for li, gi in enumerate(idxs):
                team_rank_in_group[ordered[gi]] = ranks[li]
        ord_pos = np.empty_like(ranks)
        ord_pos[ranks, np.arange(n_sims)] = np.array([ordered[i] for i in idxs], dtype=np.int64)[:, None]
        group_orders.append(ord_pos)

    if cup_format:
        fmt = cup_format
    elif len(group_orders) == 1 and group_orders[0].shape[0] >= 24:
        fmt = "swiss"
    elif len(group_orders) == 2 and all(g.shape[0] >= 8 for g in group_orders):
        fmt = "split_zones"
    else:
        fmt = "groups"

    two_legs_set: set[str] | None = (
        {normalize_round_key(r) for r in two_legs_rounds}
        if two_legs_rounds is not None
        else ({"r16"} if fmt == "split_zones" else None)
    )
    neutral_set: set[str] | None = (
        {normalize_round_key(r) for r in neutral_rounds}
        if neutral_rounds is not None
        else ({"qf", "sf", "final"} if fmt == "split_zones" else None)
    )

    tie_map: dict[tuple[int, int], list[SimMatch]] = {}
    for m in ko_matches or ():
        if m.home_id in team_map and m.away_id in team_map:
            tie_map.setdefault((min(m.home_id, m.away_id), max(m.home_id, m.away_id)), []).append(m)
    ties = [(a, b, ms) for (a, b), ms in tie_map.items()]

    extra_cols: list[str] = []
    extra_probs: dict[int, dict[str, float]] = {tid: {} for tid in ordered}
    round_arrays: dict[str, list[np.ndarray]] | None = {} if importance_out is not None else None
    using_ko_ties = bool(ties and (len(ties) & (len(ties) - 1) == 0))

    if using_ko_ties:
        r_label = (ko_round_name or "").lower()
        is_swiss_po = len(ties) == 8 and ("play-off" in r_label or "playoff" in r_label) and fmt == "swiss" and len(group_orders) == 1 and group_orders[0].shape[0] >= 24
        cur_col = "playoff" if is_swiss_po else {16: "r32", 8: "r16", 4: "qf", 2: "sf", 1: "final"}.get(len(ties), f"r{len(ties) * 2}")
        if ko_bracket and (br_pairs := ko_bracket.get(cur_col)):
            want = [(min(a, b), max(a, b)) for a, b in br_pairs]
            if len(want) == len(tie_map) and set(want) == set(tie_map.keys()):
                ties = [(a, b, tie_map[(a, b)]) for a, b in want]
        extra_cols = [cur_col]
        winners = []
        for a, b, legs in ties:
            extra_probs.setdefault(a, {})[cur_col] = 1.0
            extra_probs.setdefault(b, {})[cur_col] = 1.0
            winners.append(_simulate_fixed_tie(a, b, legs, team_map, avg_goal, home_adv, rho, n_sims, rng, outcomes_out=ko_outcomes))
        seeds = _swiss_r16_seeds(group_orders[0], winners) if is_swiss_po else winners
        ko_cols, ko_probs = _run_knockout(seeds, team_map, avg_goal, home_adv, rho, rng, two_legs_rounds=two_legs_set, neutral_rounds=neutral_set, round_arrays_out=round_arrays)
    elif fmt == "swiss" and len(group_orders) == 1 and group_orders[0].shape[0] >= 24:
        ord0, extra_cols = group_orders[0], ["playoff"]
        po_two_legs = ("playoff" in two_legs_set) if two_legs_set is not None else True
        po_neutral = ("playoff" in neutral_set) if neutral_set is not None else False
        for pos in range(8, 24):
            _add_round_probs(extra_probs, ord0[pos], "playoff", n_sims)
        po = [_simulate_knockout_tie(ord0[8 + k], ord0[23 - k], team_map, avg_goal, home_adv, rho, po_two_legs, po_neutral, rng) for k in range(8)]
        ko_cols, ko_probs = _run_knockout(_swiss_r16_seeds(ord0, po), team_map, avg_goal, home_adv, rho, rng, two_legs_rounds=two_legs_set, neutral_rounds=neutral_set, round_arrays_out=round_arrays)
    elif fmt == "split_zones" and len(group_orders) == 2 and all(g.shape[0] >= 8 for g in group_orders):
        e, w = group_orders[0], group_orders[1]
        r16_pairs = [(e[0], e[7]), (e[3], e[4]), (e[1], e[6]), (e[2], e[5]), (w[0], w[7]), (w[3], w[4]), (w[1], w[6]), (w[2], w[5])]
        r16_two_legs = ("r16" in two_legs_set) if two_legs_set is not None else True
        r16_neutral = ("r16" in neutral_set) if neutral_set is not None else False
        extra_cols, e_qf, w_qf = ["r16"], [], []
        for idx, (ta, tb) in enumerate(r16_pairs):
            _add_round_probs(extra_probs, ta, "r16", n_sims)
            _add_round_probs(extra_probs, tb, "r16", n_sims)
            if round_arrays is not None:
                round_arrays.setdefault("r16", []).extend((ta, tb))
            (e_qf if idx < 4 else w_qf).append(_simulate_knockout_tie(ta, tb, team_map, avg_goal, home_adv, rho, r16_two_legs, r16_neutral, rng))
        seeds = [x for pair in zip(e_qf, w_qf) for x in pair]
        ko_cols, ko_probs = _run_knockout(seeds, team_map, avg_goal, home_adv, rho, rng, two_legs_rounds=two_legs_set, neutral_rounds=neutral_set, round_arrays_out=round_arrays)
    else:
        default_k = 2 if all(g.shape[0] >= 2 for g in group_orders) else 1
        top_k = min(qualify_per_group if qualify_per_group is not None else default_k, min(g.shape[0] for g in group_orders))
        qual = [g[p] for p in range(top_k) for g in group_orders]
        pow2 = 1 << (len(qual).bit_length() - 1)
        seeds = [x for pair in zip(qual[: pow2 // 2], reversed(qual[pow2 // 2 : pow2])) for x in pair]
        ko_cols, ko_probs = _run_knockout(seeds, team_map, avg_goal, home_adv, rho, rng, two_legs_rounds=two_legs_set, neutral_rounds=neutral_set, round_arrays_out=round_arrays)

    if importance_out is not None and round_arrays is not None:
        active_outcomes = ko_outcomes if using_ko_ties else stage_outcomes
        if active_outcomes:
            target_cache: dict[int, list[tuple[str, np.ndarray, int]]] = {}

            def _cup_targets(tid: int) -> list[tuple[str, np.ndarray, int]]:
                if tid in target_cache:
                    return target_cache[tid]
                t_list: list[tuple[str, np.ndarray, int]] = []
                if not using_ko_ties and fmt == "swiss" and tid in team_rank_in_group:
                    r = team_rank_in_group[tid]
                    t_list.append(("top:8", r < 8, +1))
                    t_list.append(("top:24", r < 24, +1))
                for col in (extra_cols + ko_cols):
                    arrs = round_arrays.get(col)
                    if not arrs:
                        continue
                    reached = np.zeros(n_sims, dtype=bool)
                    for arr in arrs:
                        reached |= arr == tid
                    t_list.append((col, reached, +1))
                target_cache[tid] = t_list
                return t_list

            for m, out in active_outcomes:
                assert m.match_id is not None
                h_imp = _compute_team_impact(out, True, _cup_targets(m.home_id))
                a_imp = _compute_team_impact(out, False, _cup_targets(m.away_id))
                max_d = max(h_imp.drama if h_imp else 0.0, a_imp.drama if a_imp else 0.0)
                importance_out.append(SimMatchImportance(m.match_id, max_d, h_imp, a_imp))

    group_by_tid = {tid: gname for gname, tids in groups_map for tid in tids} if len(groups_map) > 1 else {}
    return extra_cols + ko_cols, [
        SimTeamOutput(
            tid, group_by_tid.get(tid), round(float(pts[i].mean()), 1), round(float(gd[i].mean()), 1),
            rounds={**{k: round(v, 4) for k, v in extra_probs.get(tid, {}).items() if v > 0}, **ko_probs.get(tid, {})},
        )
        for i, tid in enumerate(ordered)
    ]

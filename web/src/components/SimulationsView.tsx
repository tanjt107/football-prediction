"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { Crest, EmptyState, LeagueLogo, Tabs, formatTime, heatBg, spiScore } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { ChampionTournament, SimulationLeague, SimulationRow } from "@/lib/supabase";

const sumPos = (r: SimulationRow, from: number, to: number) => {
  let s = 0;
  for (let i = from; i <= to; i++) s += r.positions[`_${i}`] ?? 0;
  return s;
};

export function SimulationsView({
  leagues,
  championOdds = [],
}: {
  leagues: SimulationLeague[];
  championOdds?: ChampionTournament[];
}) {
  const { t, pickName } = useApp();
  const [mode, setMode] = useState<"sim" | "chp">("sim");
  const [selectedId, setSelectedId] = useState(leagues[0]?.league_id ?? 0);
  const [selectedGroup, setSelectedGroup] = useState("ALL");
  const [sortCol, setSortCol] = useState("win");
  const [sortDesc, setSortDesc] = useState(true);
  const [showFull, setShowFull] = useState(false);

  const [selectedPoolId, setSelectedPoolId] = useState(championOdds[0]?.hkjc_pool_id ?? "");
  const [selectedDate, setSelectedDate] = useState(championOdds[0]?.latest_date ?? "");

  const active = leagues.find((l) => l.league_id === selectedId) ?? leagues[0];
  const activePool = championOdds.find((c) => c.hkjc_pool_id === selectedPoolId) ?? championOdds[0];
  const activeDate = activePool && activePool.dates.includes(selectedDate) ? selectedDate : (activePool?.latest_date ?? "");

  const isCup = (active?.round_columns.length ?? 0) > 0;

  const groups = useMemo(() => {
    if (!active) return [];
    return [...new Set(active.rows.map((r) => r.group).filter((g): g is string => Boolean(g)))];
  }, [active]);

  const formatGroup = (g: string) => (g === "East" ? t("east") : g === "West" ? t("west") : g);

  // Latest HKJC champion odds for the currently viewed simulated league
  const liveChpByTeam = useMemo(() => {
    const m = new Map<number, number>();
    if (!active) return m;
    const pool = championOdds.find((c) => c.league_id === active.league_id);
    if (!pool) return m;
    for (const sel of pool.snapshots[pool.latest_date] ?? []) {
      if (sel.team_id != null && sel.odds != null && sel.status !== "ELIMINATED") {
        m.set(sel.team_id, sel.odds);
      }
    }
    return m;
  }, [active, championOdds]);

  const probCols = useMemo(() => {
    if (!active) return [];
    if (isCup) {
      const labels: Record<string, string> = { playoff: "Playoff", r32: "R32", r16: "R16", qf: "QF", sf: "SF", final: "Final", winner: t("champ") };
      return active.round_columns.map((rc) => ({
        key: `r:${rc}`, label: labels[rc] ?? rc.toUpperCase(), get: (r: SimulationRow) => r.rounds[rc] ?? 0, neg: false,
      }));
    }
    const n = active.position_count;
    if (showFull) {
      return Array.from({ length: n }, (_, i) => ({
        key: `_${i + 1}`, label: i === 0 ? t("champ") : `#${i + 1}`, get: (r: SimulationRow) => r.positions[`_${i + 1}`] ?? 0, neg: false,
      }));
    }
    const cols: Array<{ key: string; label: string; get: (r: SimulationRow) => number; neg: boolean }> = [
      { key: "win", label: t("champ"), get: (r) => r.positions._1 ?? 0, neg: false },
    ];
    if (active.rows.some((r) => (r.rounds.promoted ?? 0) > 0)) {
      cols.push({ key: "promo", label: t("promoted"), get: (r) => r.rounds.promoted ?? 0, neg: false });
    }
    if (active.top_spots > 1 && active.top_spots < n) {
      cols.push({ key: "top", label: `${t("topZone")}${active.top_spots}`, get: (r) => sumPos(r, 1, active.top_spots), neg: false });
    }
    if (active.playoff_spots > 0 && active.top_spots + active.playoff_spots <= n) {
      cols.push({ key: "po", label: `${t("playoff")} (${active.top_spots + 1}-${active.top_spots + active.playoff_spots})`, get: (r) => sumPos(r, active.top_spots + 1, active.top_spots + active.playoff_spots), neg: false });
    }
    if (active.rel_playoff_spots > 0 && active.relegation_spots + active.rel_playoff_spots < n) {
      const poEnd = n - active.relegation_spots;
      cols.push({ key: "relpo", label: t("relPlayoff"), get: (r) => sumPos(r, poEnd - active.rel_playoff_spots + 1, poEnd), neg: true });
    }
    if (active.relegation_spots > 0 && active.relegation_spots < n) {
      cols.push({ key: "rel", label: t("relegation"), get: (r) => sumPos(r, n - active.relegation_spots + 1, n), neg: true });
    }
    return cols;
  }, [active, isCup, showFull, t]);

  const activeGroup = selectedGroup !== "ALL" && groups.includes(selectedGroup) ? selectedGroup : "ALL";

  const rows = useMemo(() => {
    if (!active) return [];
    const col = probCols.find((c) => c.key === sortCol);
    const val = (r: SimulationRow) =>
      sortCol === "rating" ? (r.rating_linear ?? -99)
        : sortCol === "xPts" ? r.expected_points
        : sortCol === "xGD" ? r.expected_gd
        : col ? col.get(r) : (r.rounds.winner ?? r.positions._1 ?? 0);
    const filtered = activeGroup === "ALL" ? active.rows : active.rows.filter((r) => r.group === activeGroup);
    return filtered.toSorted((a, b) => (sortDesc ? val(b) - val(a) : val(a) - val(b)) || b.expected_points - a.expected_points);
  }, [active, activeGroup, probCols, sortCol, sortDesc]);

  if (!active && championOdds.length === 0) return <EmptyState />;

  const onSort = (col: string) => {
    if (sortCol === col) setSortDesc((v) => !v);
    else { setSortCol(col); setSortDesc(true); }
  };

  const showGroupCol = groups.length > 1 && activeGroup === "ALL";
  const hasLiveChp = liveChpByTeam.size > 0;

  return (
    <div className="space-y-4">
      {championOdds.length > 0 ? (
        <div className="flex flex-wrap items-center justify-between gap-3">
          <Tabs
            value={mode}
            onChange={setMode}
            options={[
              { value: "sim", label: t("simulations") },
              { value: "chp", label: `${t("hkjcChampion")} (${championOdds.length})` },
            ]}
          />
        </div>
      ) : null}

      {mode === "chp" && activePool ? (
        <div className="space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-1.5">
              {championOdds.map((c) => (
                <button
                  key={c.hkjc_pool_id}
                  type="button"
                  onClick={() => { setSelectedPoolId(c.hkjc_pool_id); setSelectedDate(c.latest_date); }}
                  className={`flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                    c.hkjc_pool_id === activePool.hkjc_pool_id
                      ? "border-slate-900 bg-slate-900 text-white dark:border-white dark:bg-white dark:text-slate-950"
                      : "border-slate-200 bg-white text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
                  }`}
                >
                  <LeagueLogo id={c.transfermarkt_id} name={c.name_en} size={16} />
                  <span>{pickName(c.name_en, c.name_zh)}</span>
                  <span
                    className={`rounded px-1.5 py-0.5 text-[10px] ${
                      c.is_simulated
                        ? "bg-emerald-500/20 text-emerald-700 dark:text-emerald-300"
                        : "bg-amber-500/20 text-amber-700 dark:text-amber-300"
                    }`}
                  >
                    {c.is_simulated ? t("simulatedTag") : t("notSimulatedTag")}
                  </span>
                </button>
              ))}
            </div>
            <div className="flex items-center gap-2 text-xs">
              <span className="text-slate-500">{t("snapshotDate")}</span>
              <select
                value={activeDate}
                onChange={(e) => setSelectedDate(e.target.value)}
                className="field cursor-pointer tabular-nums"
              >
                {activePool.dates.map((d) => (
                  <option key={d} value={d}>{d}</option>
                ))}
              </select>
              <span className="text-slate-400 tabular-nums">
                ({activePool.first_date} → {activePool.latest_date})
              </span>
            </div>
          </div>

          <div className="card overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
                <tr>
                  <th className="px-4 py-2.5">{t("team")}</th>
                  <th className="px-3 py-2.5 text-right">{t("hkjcOdds")}</th>
                  <th className="px-3 py-2.5 text-right">{t("impliedProb")}</th>
                  {activePool.is_simulated ? <th className="px-3 py-2.5 text-right">{t("modelProb")}</th> : null}
                  {activePool.is_simulated ? <th className="px-4 py-2.5 text-right">{t("edge")}</th> : null}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800/80">
                {(activePool.snapshots[activeDate] ?? []).map((sel) => {
                  const isOut = sel.status === "ELIMINATED";
                  const implied = sel.odds && sel.odds > 0 ? 1 / sel.odds : null;
                  const edge = !isOut && sel.odds && sel.model_prob != null ? sel.model_prob * sel.odds - 1 : null;
                  const diff = sel.odds != null && sel.prev_odds != null ? sel.odds - sel.prev_odds : null;
                  return (
                    <tr key={sel.hkjc_selection_id} className={`hover:bg-slate-50/70 dark:hover:bg-slate-800/40 ${isOut ? "opacity-50" : ""}`}>
                      <td className="px-4 py-2.5">
                        <div className="flex items-center gap-2">
                          <Crest id={sel.transfermarkt_id} name={sel.name_en} size={20} />
                          {sel.team_id ? (
                            <Link href={`/teams/${sel.team_id}`} className="font-medium hover:underline">
                              {pickName(sel.name_en, sel.name_zh)}
                            </Link>
                          ) : (
                            <span className="font-medium">{pickName(sel.name_en, sel.name_zh)}</span>
                          )}
                          {isOut ? (
                            <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] text-slate-600 dark:bg-slate-800 dark:text-slate-400">
                              {t("eliminated")}
                            </span>
                          ) : null}
                        </div>
                      </td>
                      <td className="whitespace-nowrap px-3 py-2.5 text-right font-semibold">
                        {sel.odds != null ? sel.odds.toFixed(2) : "—"}
                        {diff != null && Math.abs(diff) >= 0.01 ? (
                          <span className={`ml-1.5 text-[11px] font-medium ${diff < 0 ? "text-emerald-600 dark:text-emerald-400" : "text-rose-500"}`}>
                            {diff > 0 ? `+${diff.toFixed(2)}` : diff.toFixed(2)}
                          </span>
                        ) : null}
                      </td>
                      <td className="px-3 py-2.5 text-right text-slate-500">
                        {implied != null && !isOut ? `${(implied * 100).toFixed(1)}%` : "—"}
                      </td>
                      {activePool.is_simulated ? (
                        <td className="px-3 py-2.5 text-right font-medium">
                          {sel.model_prob != null && sel.model_prob >= 0.001 ? `${(sel.model_prob * 100).toFixed(1)}%` : "—"}
                        </td>
                      ) : null}
                      {activePool.is_simulated ? (
                        <td className={`px-4 py-2.5 text-right font-semibold ${edge != null && edge > 0.05 ? "text-emerald-600 dark:text-emerald-400" : "text-slate-400"}`}>
                          {edge != null ? `${edge >= 0 ? "+" : ""}${(edge * 100).toFixed(1)}%` : "—"}
                        </td>
                      ) : null}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      ) : active ? (
        <>
          <div className="flex flex-wrap items-center justify-between gap-3">
            <div className="flex flex-wrap gap-1.5">
              {leagues.map((l) => (
                <button
                  key={l.league_id}
                  type="button"
                  onClick={() => { setSelectedId(l.league_id); setSelectedGroup("ALL"); setSortCol("win"); setSortDesc(true); }}
                  className={`flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                    l.league_id === active.league_id
                      ? "border-slate-900 bg-slate-900 text-white dark:border-white dark:bg-white dark:text-slate-950"
                      : "border-slate-200 bg-white text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
                  }`}
                >
                  <LeagueLogo id={l.transfermarkt_id} name={l.name_en} size={16} />
                  <span>{pickName(l.name_en, l.name_zh)}</span>
                </button>
              ))}
            </div>
            <div className="flex items-center gap-3">
              {!isCup ? (
                <button type="button" onClick={() => setShowFull((v) => !v)} className="field cursor-pointer font-medium">
                  {showFull ? t("summaryView") : t("fullMatrix")}
                </button>
              ) : null}
              <span className="text-xs text-slate-500">{t("updatedAt")}: {formatTime(active.updated_at)}</span>
            </div>
          </div>

          {groups.length > 1 ? (
            <div className="flex flex-wrap items-center gap-2">
              <Tabs
                value={activeGroup}
                onChange={setSelectedGroup}
                options={[{ value: "ALL", label: t("all") }, ...groups.map((g) => ({ value: g, label: formatGroup(g) }))]}
              />
            </div>
          ) : null}

          <div className="card overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
                <tr>
                  <th className="sticky left-0 bg-slate-50 px-4 py-2.5 dark:bg-slate-900">{t("team")}</th>
                  {showGroupCol ? <th className="px-3 py-2.5">{t("region")}</th> : null}
                  <th className="cursor-pointer px-3 py-2.5 text-right" onClick={() => onSort("rating")}>{t("rating")}</th>
                  <th className="cursor-pointer px-3 py-2.5 text-right" onClick={() => onSort("xPts")}>{t("pts")}</th>
                  <th className="cursor-pointer px-3 py-2.5 text-right" onClick={() => onSort("xGD")}>{t("gd")}</th>
                  {probCols.map((c) => (
                    <th key={c.key} className="cursor-pointer px-3 py-2.5 text-right" onClick={() => onSort(c.key)}>{c.label}</th>
                  ))}
                  {hasLiveChp ? <th className="whitespace-nowrap px-3 py-2.5 text-right">{t("hkjcChampCol")}</th> : null}
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800/80">
                {rows.map((r) => {
                  const chpOdds = liveChpByTeam.get(r.team_id);
                  const winProb = r.rounds.winner ?? r.positions._1 ?? 0;
                  const chpEdge = chpOdds != null ? winProb * chpOdds - 1 : null;
                  return (
                    <tr key={r.team_id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                      <td className="sticky left-0 bg-white px-4 py-2.5 dark:bg-slate-900/95">
                        <Link href={`/teams/${r.team_id}`} className="flex items-center gap-2 font-medium hover:underline">
                          <Crest id={r.transfermarkt_id} name={r.name_en} size={20} />
                          <span className="whitespace-nowrap">{pickName(r.name_en, r.name_zh)}</span>
                        </Link>
                      </td>
                      {showGroupCol ? (
                        <td className="whitespace-nowrap px-3 py-2.5 text-xs text-slate-500">
                          {r.group ? formatGroup(r.group) : "—"}
                        </td>
                      ) : null}
                      <td className="px-3 py-2.5 text-right text-sm font-medium text-slate-500">
                        {r.rating_linear != null ? spiScore(r.rating_linear).toFixed(1) : "—"}
                      </td>
                      <td className="px-3 py-2.5 text-right text-sm font-semibold">{r.expected_points.toFixed(1)}</td>
                      <td className="px-3 py-2.5 text-right text-sm text-slate-500">{r.expected_gd >= 0 ? `+${r.expected_gd.toFixed(1)}` : r.expected_gd.toFixed(1)}</td>
                      {probCols.map((c) => {
                        const p = c.get(r);
                        const bg = c.neg ? (p >= 0.45 ? "bg-rose-500/25 font-semibold text-rose-800 dark:text-rose-200" : p >= 0.15 ? "bg-rose-500/10" : "") : heatBg(p);
                        return <td key={c.key} className={`px-3 py-2.5 text-right text-sm font-medium ${bg}`}>{p >= 0.005 ? `${(p * 100).toFixed(0)}%` : "—"}</td>;
                      })}
                      {hasLiveChp ? (
                        <td className={`whitespace-nowrap px-3 py-2.5 text-right text-sm font-medium ${chpEdge != null && chpEdge > 0.05 ? "font-semibold text-emerald-600 dark:text-emerald-400" : "text-slate-500"}`}>
                          {chpOdds != null ? chpOdds.toFixed(2) : "—"}
                        </td>
                      ) : null}
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </>
      ) : (
        <EmptyState />
      )}
    </div>
  );
}

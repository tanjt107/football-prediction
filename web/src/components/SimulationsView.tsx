"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { Crest, EmptyState, LeagueLogo, Tabs, formatTime, heatBg, spiScore } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { SimulationLeague, SimulationRow } from "@/lib/supabase";

const sumPos = (r: SimulationRow, from: number, to: number) => {
  let s = 0;
  for (let i = from; i <= to; i++) s += r.positions[`_${i}`] ?? 0;
  return s;
};

export function SimulationsView({ leagues }: { leagues: SimulationLeague[] }) {
  const { t, pickName } = useApp();
  const [selectedId, setSelectedId] = useState(leagues[0]?.league_id ?? 0);
  const [selectedGroup, setSelectedGroup] = useState("ALL");
  const [sortCol, setSortCol] = useState("win");
  const [sortDesc, setSortDesc] = useState(true);
  const [showFull, setShowFull] = useState(false);

  const active = leagues.find((l) => l.league_id === selectedId) ?? leagues[0];

  const isCup = (active?.round_columns.length ?? 0) > 0;

  const groups = useMemo(() => {
    if (!active) return [];
    return [...new Set(active.rows.map((r) => r.group).filter((g): g is string => Boolean(g)))];
  }, [active]);

  const formatGroup = (g: string) => (g === "East" ? t("east") : g === "West" ? t("west") : g);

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

  if (!active) return <EmptyState />;

  const onSort = (col: string) => {
    if (sortCol === col) setSortDesc((v) => !v);
    else { setSortCol(col); setSortDesc(true); }
  };

  const showGroupCol = groups.length > 1 && activeGroup === "ALL";

  return (
    <div className="space-y-4">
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
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800/80">
            {rows.map((r) => (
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
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

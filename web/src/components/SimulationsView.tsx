"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { Crest, EmptyState, formatTime, heatBg } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { SimulationLeague, SimulationRow } from "@/lib/supabase";

export function SimulationsView({ leagues }: { leagues: SimulationLeague[] }) {
  const { t, pickName } = useApp();
  const [selectedId, setSelectedId] = useState(leagues[0]?.league_id ?? 0);
  const [sortCol, setSortCol] = useState("_default");
  const [sortDesc, setSortDesc] = useState(true);

  const active = leagues.find((l) => l.league_id === selectedId) ?? leagues[0];

  const probCols = useMemo(() => {
    if (!active) return [];
    const rounds = active.round_columns.map((rc) => ({ key: `r:${rc}`, label: rc.replaceAll("_", " "), get: (r: SimulationRow) => r.rounds[rc] ?? 0 }));
    const pos = Array.from({ length: active.position_count }, (_, i) => ({
      key: `_${i + 1}`, label: i === 0 ? t("champ") : `#${i + 1}`, get: (r: SimulationRow) => r.positions[`_${i + 1}`] ?? 0,
    }));
    return [...rounds, ...pos];
  }, [active, t]);

  const rows = useMemo(() => {
    if (!active) return [];
    const col = probCols.find((c) => c.key === sortCol);
    const val = (r: SimulationRow) =>
      sortCol === "xPts" ? r.expected_points : sortCol === "xGD" ? r.expected_gd
        : col ? col.get(r) : (r.rounds.winner ?? r.positions._1 ?? r.expected_points);
    return active.rows.toSorted((a, b) => (sortDesc ? val(b) - val(a) : val(a) - val(b)) || b.expected_points - a.expected_points);
  }, [active, probCols, sortCol, sortDesc]);

  if (!active) return <EmptyState />;

  const onSort = (col: string) => {
    if (sortCol === col) setSortDesc((v) => !v);
    else { setSortCol(col); setSortDesc(true); }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {leagues.map((l) => (
            <button
              key={l.league_id}
              type="button"
              onClick={() => { setSelectedId(l.league_id); setSortCol("_default"); setSortDesc(true); }}
              className={`rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
                l.league_id === active.league_id
                  ? "border-slate-900 bg-slate-900 text-white dark:border-white dark:bg-white dark:text-slate-950"
                  : "border-slate-200 bg-white text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
              }`}
            >
              {pickName(l.name_en, l.name_zh)}
            </button>
          ))}
        </div>
        <span className="text-xs text-slate-500">{t("updatedAt")}: {formatTime(active.updated_at)}</span>
      </div>

      <div className="card overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead className="border-b border-slate-200 bg-slate-50 text-slate-500 dark:border-slate-800 dark:bg-slate-900">
            <tr>
              <th className="sticky left-0 bg-slate-50 px-4 py-2.5 dark:bg-slate-900">{t("team")}</th>
              <th className="cursor-pointer px-3 py-2.5 text-right" onClick={() => onSort("xPts")}>{t("pts")}</th>
              <th className="cursor-pointer px-3 py-2.5 text-right" onClick={() => onSort("xGD")}>{t("gd")}</th>
              {probCols.map((c) => (
                <th key={c.key} className="cursor-pointer px-2.5 py-2.5 text-right uppercase" onClick={() => onSort(c.key)}>{c.label}</th>
              ))}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800/80">
            {rows.map((r) => (
              <tr key={r.team_id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                <td className="sticky left-0 bg-white px-4 py-2 dark:bg-slate-900/95">
                  <Link href={`/teams/${r.team_id}`} className="flex items-center gap-2 font-medium hover:underline">
                    <Crest id={r.transfermarkt_id} name={r.name_en} size={20} />
                    <span className="whitespace-nowrap">{pickName(r.name_en, r.name_zh)}</span>
                  </Link>
                </td>
                <td className="px-3 py-2 text-right font-semibold">{r.expected_points.toFixed(1)}</td>
                <td className="px-3 py-2 text-right text-slate-500">{r.expected_gd >= 0 ? `+${r.expected_gd.toFixed(1)}` : r.expected_gd.toFixed(1)}</td>
                {probCols.map((c) => {
                  const p = c.get(r);
                  return <td key={c.key} className={`px-2.5 py-2 text-right ${heatBg(p)}`}>{p >= 0.005 ? `${(p * 100).toFixed(0)}%` : "—"}</td>;
                })}
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

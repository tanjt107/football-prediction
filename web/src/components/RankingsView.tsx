"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { Crest, EmptyState, Tabs, expGoalRate, formatTime, spiScore } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { RankingsData } from "@/lib/supabase";

type SortKey = "rank" | "offence" | "defence" | "rating_linear";

export function RankingsView({ data }: { data: RankingsData }) {
  const { t, pickName } = useApp();
  const [teamType, setTeamType] = useState<"Club" | "International">("Club");
  const [query, setQuery] = useState("");
  const [sortKey, setSortKey] = useState<SortKey>("rank");
  const [sortAsc, setSortAsc] = useState(true);

  const current = data[teamType];
  const rows = useMemo(() => {
    const q = query.trim().toLowerCase();
    const list = q
      ? current.rows.filter((r) => `${r.name_en} ${r.name_zh ?? ""} ${r.league_en ?? ""} ${r.league_zh ?? ""} ${r.country}`.toLowerCase().includes(q))
      : current.rows;
    return list.toSorted((a, b) => (sortAsc ? a[sortKey] - b[sortKey] : b[sortKey] - a[sortKey]));
  }, [current.rows, query, sortKey, sortAsc]);

  const onSort = (k: SortKey) => {
    if (sortKey === k) setSortAsc((v) => !v);
    else { setSortKey(k); setSortAsc(k === "rank" || k === "defence"); }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex items-center gap-3">
          <Tabs
            value={teamType}
            onChange={setTeamType}
            options={[{ value: "Club", label: t("club") }, { value: "International", label: t("international") }]}
          />
          {current.updated_at ? <span className="text-xs text-slate-500">{t("updatedAt")}: {formatTime(current.updated_at)}</span> : null}
        </div>
        <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("search")} className="field w-56" />
      </div>

      {rows.length === 0 ? <EmptyState /> : (
        <div className="card overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              <tr>
                <th className="cursor-pointer px-4 py-2.5" onClick={() => onSort("rank")}>{t("rank")}</th>
                <th className="px-4 py-2.5">{t("team")}</th>
                {teamType === "Club" ? <th className="px-4 py-2.5">{t("league")}</th> : null}
                <th className="cursor-pointer px-4 py-2.5 text-right" onClick={() => onSort("offence")}>{t("offence")}</th>
                <th className="cursor-pointer px-4 py-2.5 text-right" onClick={() => onSort("defence")}>{t("defence")}</th>
                <th className="cursor-pointer px-4 py-2.5 text-right" onClick={() => onSort("rating_linear")}>{t("rating")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800/80">
              {rows.map((r) => (
                <tr key={r.solver_id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-2.5 font-medium text-slate-500">{r.rank}</td>
                  <td className="px-4 py-2.5">
                    <Link href={`/teams/${r.team_id}`} className="flex items-center gap-2.5 font-medium hover:underline">
                      <Crest id={r.transfermarkt_id} name={r.name_en} />
                      <span>{pickName(r.name_en, r.name_zh)}</span>
                    </Link>
                  </td>
                  {teamType === "Club" ? <td className="px-4 py-2.5 text-xs text-slate-500">{r.league_en ? pickName(r.league_en, r.league_zh) : "—"}</td> : null}
                  <td className="px-4 py-2.5 text-right text-emerald-600 dark:text-emerald-400">{expGoalRate(r.offence, current.avg_goal).toFixed(2)}</td>
                  <td className="px-4 py-2.5 text-right text-sky-600 dark:text-sky-400">{expGoalRate(r.defence, current.avg_goal).toFixed(2)}</td>
                  <td className="px-4 py-2.5 text-right font-semibold">{spiScore(r.rating_linear).toFixed(1)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

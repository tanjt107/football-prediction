"use client";

import { useMemo, useState } from "react";
import { EmptyState, SortTh, Tabs, TeamLink, expGoalRate, formatTime, spiScore } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { RankingRow, RankingsData } from "@/lib/supabase";

type SortKey = "rank" | "offence" | "defence" | "rating_linear" | "delta";

const ratingDelta = (r: RankingRow) =>
  r.prev_rating_linear != null ? spiScore(r.rating_linear) - spiScore(r.prev_rating_linear) : null;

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
    return list.toSorted((a, b) => {
      if (sortKey === "delta") {
        const da = ratingDelta(a), db = ratingDelta(b);
        if (da == null && db == null) return a.rank - b.rank;
        if (da == null) return 1;
        if (db == null) return -1;
        return sortAsc ? da - db : db - da;
      }
      return sortAsc ? a[sortKey] - b[sortKey] : b[sortKey] - a[sortKey];
    });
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
                <SortTh label={t("rank")} active={sortKey === "rank"} desc={!sortAsc} align="left" className="px-4" onClick={() => onSort("rank")} />
                <th className="px-4 py-2.5">{t("team")}</th>
                {teamType === "Club" ? <th className="px-4 py-2.5">{t("league")}</th> : null}
                <SortTh label={t("offence")} active={sortKey === "offence"} desc={!sortAsc} className="px-4" onClick={() => onSort("offence")} />
                <SortTh label={t("defence")} active={sortKey === "defence"} desc={!sortAsc} className="px-4" onClick={() => onSort("defence")} />
                <SortTh label={t("rating")} active={sortKey === "rating_linear"} desc={!sortAsc} className="px-4" onClick={() => onSort("rating_linear")} />
                <SortTh
                  label={`${t("trend")}${current.compare_days ? ` (${current.compare_days}${t("daysUnit")})` : ""}`}
                  active={sortKey === "delta"}
                  desc={!sortAsc}
                  className="px-4"
                  onClick={() => onSort("delta")}
                />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800/80">
              {rows.map((r) => {
                const delta = ratingDelta(r);
                return (
                  <tr key={r.solver_id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-2.5 font-medium text-slate-500">{r.rank}</td>
                    <td className="px-4 py-2.5">
                      <TeamLink team={{ id: r.team_id, name_en: r.name_en, name_zh: r.name_zh, transfermarkt_id: r.transfermarkt_id }} />
                    </td>
                    {teamType === "Club" ? <td className="px-4 py-2.5 text-xs text-slate-500">{r.league_en ? pickName(r.league_en, r.league_zh) : "—"}</td> : null}
                    <td className="px-4 py-2.5 text-right text-emerald-600 dark:text-emerald-400">{expGoalRate(r.offence, current.avg_goal).toFixed(2)}</td>
                    <td className="px-4 py-2.5 text-right text-sky-600 dark:text-sky-400">{expGoalRate(r.defence, current.avg_goal).toFixed(2)}</td>
                    <td className="px-4 py-2.5 text-right font-semibold">{spiScore(r.rating_linear).toFixed(1)}</td>
                    <td className="whitespace-nowrap px-4 py-2.5 text-right text-xs font-medium">
                      {delta == null ? (
                        <span className="text-slate-400">—</span>
                      ) : delta >= 0.05 ? (
                        <span className="text-emerald-600 dark:text-emerald-400">▲ +{delta.toFixed(1)}</span>
                      ) : delta <= -0.05 ? (
                        <span className="text-rose-600 dark:text-rose-400">▼ {delta.toFixed(1)}</span>
                      ) : (
                        <span className="text-slate-400">0.0</span>
                      )}
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

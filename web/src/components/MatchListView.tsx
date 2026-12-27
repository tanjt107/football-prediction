"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Crest, EmptyState, ProbBar, Tabs, formatTime } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { MatchItem } from "@/lib/supabase";

export function MatchListView({
  mode, matches, startDate, endDate,
}: {
  mode: "upcoming" | "results"; matches: MatchItem[]; startDate?: string; endDate?: string;
}) {
  const { t, pickName } = useApp();
  const router = useRouter();
  const [typeFilter, setTypeFilter] = useState<"all" | "Club" | "International">("all");
  const [query, setQuery] = useState("");
  const [start, setStart] = useState(startDate ?? "");
  const [end, setEnd] = useState(endDate ?? "");

  const grouped = useMemo(() => {
    const q = query.trim().toLowerCase();
    const map = new Map<number, { league: MatchItem["league"]; items: MatchItem[] }>();
    for (const m of matches) {
      if (typeFilter !== "all" && m.league.type !== typeFilter) continue;
      if (q && !`${m.home.name_en} ${m.home.name_zh ?? ""} ${m.away.name_en} ${m.away.name_zh ?? ""} ${m.league.name_en} ${m.league.name_zh ?? ""}`.toLowerCase().includes(q)) continue;
      const g = map.get(m.league.id) ?? { league: m.league, items: [] };
      g.items.push(m);
      map.set(m.league.id, g);
    }
    return [...map.values()].sort((a, b) => a.league.display_order - b.league.display_order || a.league.name_en.localeCompare(b.league.name_en));
  }, [matches, typeFilter, query]);

  const applyDates = (s: string, e: string) => {
    setStart(s);
    setEnd(e);
    if (s && e) router.replace(`/results?start=${s}&end=${e}`);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs
          value={typeFilter}
          onChange={setTypeFilter}
          options={[{ value: "all", label: t("all") }, { value: "Club", label: t("club") }, { value: "International", label: t("international") }]}
        />
        <div className="flex flex-wrap items-center gap-2">
          {mode === "results" ? (
            <div className="flex items-center gap-2 text-xs">
              <span className="text-slate-500">{t("from")}</span>
              <input type="date" value={start} onChange={(e) => applyDates(e.target.value, end)} className="field" />
              <span className="text-slate-500">{t("to")}</span>
              <input type="date" value={end} onChange={(e) => applyDates(start, e.target.value)} className="field" />
            </div>
          ) : null}
          <input type="search" value={query} onChange={(e) => setQuery(e.target.value)} placeholder={t("search")} className="field w-52" />
        </div>
      </div>

      {grouped.length === 0 ? <EmptyState /> : grouped.map(({ league, items }) => (
        <section key={league.id} className="card">
          <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50/80 px-4 py-2.5 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="text-sm font-semibold">{pickName(league.name_en, league.name_zh)}</h2>
            <span className="text-xs text-slate-400">{items.length}</span>
          </div>
          <div className="divide-y divide-slate-100 dark:divide-slate-800/80">
            {items.map((m) => {
              const outcome = mode === "results" && m.home_goals != null && m.away_goals != null
                ? (m.home_goals > m.away_goals ? "H" : m.home_goals < m.away_goals ? "A" : "D") : null;
              return (
                <div key={m.id} className="grid grid-cols-1 items-center gap-3 px-4 py-3 md:grid-cols-[90px_1fr_110px_180px_120px]">
                  <div className="flex items-center gap-1.5 text-xs tabular-nums text-slate-500">
                    <span>{formatTime(m.kickoff_at)}</span>
                    {m.is_neutral ? <span className="rounded bg-slate-200 px-1 text-[10px] dark:bg-slate-800">N</span> : null}
                  </div>
                  <div className="flex items-center gap-3">
                    <Link href={`/teams/${m.home.id}`} className="flex min-w-0 flex-1 items-center justify-end gap-2 text-right text-sm font-medium hover:underline">
                      <span className="truncate">{pickName(m.home.name_en, m.home.name_zh)}</span>
                      <Crest id={m.home.transfermarkt_id} name={m.home.name_en} />
                    </Link>
                    {outcome ? (
                      <span className="shrink-0 rounded-md bg-slate-900 px-2.5 py-0.5 text-sm font-bold tabular-nums text-white dark:bg-slate-100 dark:text-slate-950">
                        {m.home_goals} - {m.away_goals}
                      </span>
                    ) : <span className="shrink-0 text-xs text-slate-400">vs</span>}
                    <Link href={`/teams/${m.away.id}`} className="flex min-w-0 flex-1 items-center gap-2 text-sm font-medium hover:underline">
                      <Crest id={m.away.transfermarkt_id} name={m.away.name_en} />
                      <span className="truncate">{pickName(m.away.name_en, m.away.name_zh)}</span>
                    </Link>
                  </div>
                  <div className="text-center text-xs tabular-nums text-slate-500">
                    {m.pred ? `${m.pred.home_exp.toFixed(2)} - ${m.pred.away_exp.toFixed(2)}` : "—"}
                  </div>
                  <ProbBar h={m.pred?.prob_home ?? null} d={m.pred?.prob_draw ?? null} a={m.pred?.prob_away ?? null} highlight={outcome} />
                  <div className="text-right text-[11px] tabular-nums text-slate-500">
                    {m.odds?.had_h && m.odds.had_d && m.odds.had_a
                      ? `${m.odds.had_h.toFixed(2)} / ${m.odds.had_d.toFixed(2)} / ${m.odds.had_a.toFixed(2)}`
                      : "—"}
                  </div>
                </div>
              );
            })}
          </div>
        </section>
      ))}
    </div>
  );
}

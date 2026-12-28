"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { EmptyState, LeagueLogo, ProbBar, Tabs, TeamLink, formatTime, matchOutcome } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { MatchItem } from "@/lib/supabase";

const isCoreLeague = (l: MatchItem["league"]) =>
  l.type === "International" || l.hkjc_id !== null || l.country === "Hong Kong" || l.country === "China" || l.display_order < 50;

export function MatchListView({
  mode, matches, startDate, endDate,
}: {
  mode: "upcoming" | "results"; matches: MatchItem[]; startDate?: string; endDate?: string;
}) {
  const { t, pickName } = useApp();
  const router = useRouter();
  const [typeFilter, setTypeFilter] = useState<"all" | "Club" | "International">("all");
  const [showOther, setShowOther] = useState(false);
  const [query, setQuery] = useState("");
  const [start, setStart] = useState(startDate ?? "");
  const [end, setEnd] = useState(endDate ?? "");

  const { grouped, hiddenCount } = useMemo(() => {
    const q = query.trim().toLowerCase();
    const map = new Map<number, { league: MatchItem["league"]; items: MatchItem[] }>();
    let hidden = 0;
    for (const m of matches) {
      if (typeFilter !== "all" && m.league.type !== typeFilter) continue;
      if (q && !`${m.home.name_en} ${m.home.name_zh ?? ""} ${m.away.name_en} ${m.away.name_zh ?? ""} ${m.league.name_en} ${m.league.name_zh ?? ""}`.toLowerCase().includes(q)) continue;
      if (!showOther && !q && !isCoreLeague(m.league)) {
        hidden++;
        continue;
      }
      const g = map.get(m.league.id) ?? { league: m.league, items: [] };
      g.items.push(m);
      map.set(m.league.id, g);
    }
    const list = [...map.values()].sort(
      (a, b) => Number(isCoreLeague(b.league)) - Number(isCoreLeague(a.league)) || a.league.display_order - b.league.display_order || a.league.name_en.localeCompare(b.league.name_en)
    );
    return { grouped: list, hiddenCount: hidden };
  }, [matches, typeFilter, query, showOther]);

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
          {hiddenCount > 0 || showOther ? (
            <button type="button" onClick={() => setShowOther((v) => !v)} className="field cursor-pointer text-slate-600 dark:text-slate-300">
              {showOther ? t("hideOtherLeagues") : `${t("showOtherLeagues")} (${hiddenCount})`}
            </button>
          ) : null}
        </div>
      </div>

      {grouped.length === 0 ? <EmptyState /> : grouped.map(({ league, items }) => (
        <section key={league.id} className="card">
          <div className="flex items-center justify-between border-b border-slate-200 bg-slate-50/80 px-4 py-2.5 dark:border-slate-800 dark:bg-slate-900">
            <h2 className="flex items-center gap-2 text-sm font-semibold">
              <LeagueLogo id={league.transfermarkt_id} name={league.name_en} size={20} />
              <span>{pickName(league.name_en, league.name_zh)}</span>
            </h2>
            <span className="text-xs text-slate-400">{items.length}</span>
          </div>
          <div className="hidden grid-cols-[88px_1fr_104px_176px_176px] gap-3 border-b border-slate-100 px-4 py-1.5 text-[11px] font-medium text-slate-400 dark:border-slate-800/80 md:grid">
            <span></span>
            <span className="text-center">{t("matches")}</span>
            <span className="text-center">{t("expGoals")}</span>
            <span className="text-center">{t("winProb")}</span>
            <span className="text-center">{t("hkjcOdds")}</span>
          </div>
          <div className="divide-y divide-slate-100 dark:divide-slate-800/80">
            {items.map((m) => {
              const outcome = mode === "results" ? matchOutcome(m.home_goals, m.away_goals) : null;
              return (
                <div key={m.id} className="grid grid-cols-1 items-center gap-3 px-4 py-3 md:grid-cols-[88px_1fr_104px_176px_176px]">
                  <div className="flex items-center gap-1.5 text-xs tabular-nums text-slate-500">
                    <span>{formatTime(m.kickoff_at)}</span>
                    {m.is_neutral ? <span className="rounded bg-slate-200 px-1 text-[10px] dark:bg-slate-800">N</span> : null}
                  </div>
                  <div className="flex items-center gap-3">
                    <TeamLink team={m.home} reverse className="flex-1 text-sm" />
                    {outcome ? (
                      <span className="shrink-0 rounded-md bg-slate-900 px-2.5 py-0.5 text-sm font-bold tabular-nums text-white dark:bg-slate-100 dark:text-slate-950">
                        {m.home_goals} - {m.away_goals}
                      </span>
                    ) : <span className="shrink-0 text-xs text-slate-400">vs</span>}
                    <TeamLink team={m.away} className="flex-1 text-sm" />
                  </div>
                  <div className="text-center text-sm font-semibold tabular-nums text-slate-800 dark:text-slate-100">
                    {m.pred ? `${m.pred.home_exp.toFixed(2)} - ${m.pred.away_exp.toFixed(2)}` : "—"}
                  </div>
                  <ProbBar h={m.pred?.prob_home ?? null} d={m.pred?.prob_draw ?? null} a={m.pred?.prob_away ?? null} highlight={outcome} />
                  <div className="grid grid-cols-3 gap-1 text-center text-xs font-semibold tabular-nums">
                    {m.odds?.had_h && m.odds.had_d && m.odds.had_a ? (
                      [m.odds.had_h, m.odds.had_d, m.odds.had_a].map((v, i) => (
                        <span key={i} className="rounded-md bg-slate-100 px-1.5 py-1 text-slate-800 dark:bg-slate-800 dark:text-slate-100">
                          {v.toFixed(2)}
                        </span>
                      ))
                    ) : <span className="col-span-3 text-slate-400">—</span>}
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

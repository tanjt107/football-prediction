"use client";

import { useMemo, useState } from "react";
import { useRouter } from "next/navigation";
import { EmptyState, LeagueLogo, ProbBar, Tabs, TeamLink, formatTime, matchOutcome } from "@/components/Ui";
import { useApp, type DictKey } from "@/lib/i18n";
import type { MatchItem, ScenarioProbs, TeamRef } from "@/lib/supabase";

const isCoreLeague = (l: MatchItem["league"]) =>
  l.type === "International" || l.hkjc_id !== null || l.country === "Hong Kong" || l.country === "China" || l.display_order < 50;

const NEGATIVE_TARGETS = new Set(["relegation", "rel_playoff"]);
const SPOTLIGHT_PAGE_SIZE = 15;
const MIN_TEAM_SWING = 2.0;
const MIN_TEAM_DRAMA = 1.0;

type TeamScenarioRow = {
  team: TeamRef;
  target: string;
  drama: number;
  swing: number;
  probs: ScenarioProbs;
};

function getSpotlightRows(m: MatchItem): TeamScenarioRow[] {
  const imp = m.importance;
  if (!imp) return [];
  const rows: TeamScenarioRow[] = [];
  if (imp.home_target && imp.home_probs && imp.home_swing >= MIN_TEAM_SWING && imp.home_drama >= MIN_TEAM_DRAMA) {
    rows.push({ team: m.home, target: imp.home_target, drama: imp.home_drama, swing: imp.home_swing, probs: imp.home_probs });
  }
  if (imp.away_target && imp.away_probs && imp.away_swing >= MIN_TEAM_SWING && imp.away_drama >= MIN_TEAM_DRAMA) {
    rows.push({ team: m.away, target: imp.away_target, drama: imp.away_drama, swing: imp.away_swing, probs: imp.away_probs });
  }
  return rows;
}

function formatTargetLabel(target: string, t: (k: DictKey) => string): string {
  if (target === "title" || target === "winner") return t("champ");
  if (target.startsWith("top:")) return `${t("topZone")}${target.slice(4)}`;
  const map: Record<string, DictKey> = {
    promoted: "promoted",
    playoff: "playoff",
    rel_playoff: "relPlayoff",
    relegation: "relegation",
    r32: "roundR32",
    r16: "roundR16",
    qf: "roundQF",
    sf: "roundSF",
    final: "roundFinal",
  };
  return map[target] ? t(map[target]) : target.toUpperCase();
}

const fmtPct = (p: number) => `${Math.round(p * 100)}%`;

function scenarioCellCls(val: number, base: number, isNegative: boolean): string {
  const delta = val - base;
  if (Math.abs(delta) < 0.015) return "text-slate-600 dark:text-slate-300";
  const good = isNegative ? -delta : delta;
  return good > 0
    ? "bg-emerald-500/15 font-semibold text-emerald-700 dark:text-emerald-300"
    : "bg-rose-500/15 font-semibold text-rose-700 dark:text-rose-300";
}

function dramaBadgeCls(score: number): string {
  if (score >= 35) return "bg-rose-500/15 text-rose-700 ring-1 ring-rose-500/30 dark:text-rose-300";
  if (score >= 15) return "bg-amber-500/15 text-amber-700 ring-1 ring-amber-500/30 dark:text-amber-300";
  return "bg-sky-500/15 text-sky-700 ring-1 ring-sky-500/30 dark:text-sky-300";
}

const pillCls = (active: boolean) =>
  `flex cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
    active
      ? "border-slate-900 bg-slate-900 text-white dark:border-white dark:bg-white dark:text-slate-950"
      : "border-slate-200 bg-white text-slate-600 hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
  }`;

export function MatchListView({
  mode, matches, startDate, endDate, initialView = "all",
}: {
  mode: "upcoming" | "results"; matches: MatchItem[]; startDate?: string; endDate?: string; initialView?: "all" | "spotlight";
}) {
  const { t, pickName } = useApp();
  const router = useRouter();
  const [view, setView] = useState<"all" | "spotlight">(mode === "upcoming" ? initialView : "all");
  const [typeFilter, setTypeFilter] = useState<"all" | "Club" | "International">("all");
  const [spotlightLeague, setSpotlightLeague] = useState<number>(0);
  const [visibleCount, setVisibleCount] = useState<number>(SPOTLIGHT_PAGE_SIZE);
  const [showOther, setShowOther] = useState(false);
  const [query, setQuery] = useState("");
  const [start, setStart] = useState(startDate ?? "");
  const [end, setEnd] = useState(endDate ?? "");

  const switchView = (next: "all" | "spotlight") => {
    setView(next);
    setVisibleCount(SPOTLIGHT_PAGE_SIZE);
    if (mode === "upcoming") {
      router.replace(next === "spotlight" ? "/?view=spotlight" : "/", { scroll: false });
    }
  };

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

  const { spotlightAll, spotlightLeagues } = useMemo(() => {
    const q = query.trim().toLowerCase();
    const items: Array<{ match: MatchItem; rows: TeamScenarioRow[]; maxDrama: number }> = [];
    const lgMap = new Map<number, { league: MatchItem["league"]; count: number }>();

    for (const m of matches) {
      if (typeFilter !== "all" && m.league.type !== typeFilter) continue;
      if (q && !`${m.home.name_en} ${m.home.name_zh ?? ""} ${m.away.name_en} ${m.away.name_zh ?? ""} ${m.league.name_en} ${m.league.name_zh ?? ""}`.toLowerCase().includes(q)) continue;
      const rows = getSpotlightRows(m);
      if (rows.length === 0) continue;
      const maxDrama = Math.max(...rows.map((r) => r.drama));
      items.push({ match: m, rows, maxDrama });
      const entry = lgMap.get(m.league.id) ?? { league: m.league, count: 0 };
      entry.count++;
      lgMap.set(m.league.id, entry);
    }

    items.sort((a, b) => b.maxDrama - a.maxDrama || a.match.kickoff_at.localeCompare(b.match.kickoff_at));
    const leagues = [...lgMap.values()].sort(
      (a, b) => a.league.display_order - b.league.display_order || a.league.name_en.localeCompare(b.league.name_en)
    );
    return { spotlightAll: items, spotlightLeagues: leagues };
  }, [matches, typeFilter, query]);

  const activeSpotlightLeague = spotlightLeague !== 0 && spotlightLeagues.some((l) => l.league.id === spotlightLeague) ? spotlightLeague : 0;
  const spotlightFiltered = useMemo(
    () => (activeSpotlightLeague === 0 ? spotlightAll : spotlightAll.filter((x) => x.match.league.id === activeSpotlightLeague)),
    [spotlightAll, activeSpotlightLeague]
  );

  const applyDates = (s: string, e: string) => {
    setStart(s);
    setEnd(e);
    if (s && e) router.replace(`/results?start=${s}&end=${e}`);
  };

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap items-center gap-2">
          {mode === "upcoming" ? (
            <Tabs
              value={view}
              onChange={switchView}
              options={[
                { value: "all", label: t("allMatches") },
                { value: "spotlight", label: t("spotlight") },
              ]}
            />
          ) : null}
          <Tabs
            value={typeFilter}
            onChange={setTypeFilter}
            options={[{ value: "all", label: t("all") }, { value: "Club", label: t("club") }, { value: "International", label: t("international") }]}
          />
        </div>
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
          {view === "all" && (hiddenCount > 0 || showOther) ? (
            <button type="button" onClick={() => setShowOther((v) => !v)} className="field cursor-pointer text-slate-600 dark:text-slate-300">
              {showOther ? t("hideOtherLeagues") : `${t("showOtherLeagues")} (${hiddenCount})`}
            </button>
          ) : null}
        </div>
      </div>

      {view === "spotlight" ? (
        <div className="space-y-4">
          {spotlightLeagues.length > 1 ? (
            <div className="flex flex-wrap gap-1.5">
              <button
                type="button"
                onClick={() => { setSpotlightLeague(0); setVisibleCount(SPOTLIGHT_PAGE_SIZE); }}
                className={pillCls(activeSpotlightLeague === 0)}
              >
                <span>{t("allLeagues")}</span>
                <span className="opacity-65">{spotlightAll.length}</span>
              </button>
              {spotlightLeagues.map(({ league, count }) => (
                <button
                  key={league.id}
                  type="button"
                  onClick={() => { setSpotlightLeague(league.id); setVisibleCount(SPOTLIGHT_PAGE_SIZE); }}
                  className={pillCls(activeSpotlightLeague === league.id)}
                >
                  <LeagueLogo id={league.transfermarkt_id} name={league.name_en} size={15} />
                  <span>{pickName(league.name_en, league.name_zh)}</span>
                  <span className="opacity-65">{count}</span>
                </button>
              ))}
            </div>
          ) : null}

          {spotlightFiltered.length === 0 ? (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white/60 p-10 text-center dark:border-slate-800 dark:bg-slate-900/40">
              <p className="text-sm text-slate-500 dark:text-slate-400">{t("noSpotlight")}</p>
            </div>
          ) : (
            <>
              <div className="space-y-3">
                {spotlightFiltered.slice(0, visibleCount).map(({ match: m, rows, maxDrama }) => (
                  <section key={m.id} className="card overflow-hidden">
                    <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200/80 bg-slate-50/80 px-4 py-2 dark:border-slate-800 dark:bg-slate-900">
                      <div className="flex items-center gap-2 text-xs text-slate-500 dark:text-slate-400">
                        <span className="tabular-nums">{formatTime(m.kickoff_at)}</span>
                        {m.is_neutral ? <span className="rounded bg-slate-200 px-1 text-[10px] dark:bg-slate-800">N</span> : null}
                        <span className="text-slate-300 dark:text-slate-700">·</span>
                        <LeagueLogo id={m.league.transfermarkt_id} name={m.league.name_en} size={16} />
                        <span className="font-medium text-slate-700 dark:text-slate-200">{pickName(m.league.name_en, m.league.name_zh)}</span>
                      </div>
                      <span className={`rounded-md px-2 py-0.5 text-xs font-semibold tabular-nums ${dramaBadgeCls(maxDrama)}`}>
                        {t("drama")} {maxDrama.toFixed(1)}
                      </span>
                    </div>

                    <div className="flex items-center gap-3 px-4 py-2.5">
                      <TeamLink team={m.home} reverse className="flex-1 text-sm font-semibold" />
                      <span className="shrink-0 text-xs text-slate-400">vs</span>
                      <TeamLink team={m.away} className="flex-1 text-sm font-semibold" />
                    </div>

                    <div className="overflow-x-auto border-t border-slate-100 dark:border-slate-800/80">
                      <table className="w-full text-left text-xs">
                        <thead className="bg-slate-50/50 text-[11px] text-slate-400 dark:bg-slate-900/50">
                          <tr>
                            <th className="px-4 py-1.5 font-medium">{t("team")}</th>
                            <th className="px-3 py-1.5 font-medium">{t("battleFor")}</th>
                            <th className="px-3 py-1.5 text-right font-medium">{t("baseline")}</th>
                            <th className="px-3 py-1.5 text-right font-medium tabular-nums">
                              {t("ifHomeWin")}{m.pred ? ` (${fmtPct(m.pred.prob_home)})` : ""}
                            </th>
                            <th className="px-3 py-1.5 text-right font-medium tabular-nums">
                              {t("ifDraw")}{m.pred ? ` (${fmtPct(m.pred.prob_draw)})` : ""}
                            </th>
                            <th className="px-4 py-1.5 text-right font-medium tabular-nums">
                              {t("ifAwayWin")}{m.pred ? ` (${fmtPct(m.pred.prob_away)})` : ""}
                            </th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800/80">
                          {rows.map((r) => {
                            const isNeg = NEGATIVE_TARGETS.has(r.target);
                            return (
                              <tr key={r.team.id}>
                                <td className="px-4 py-2">
                                  <TeamLink team={r.team} size={18} className="text-xs font-medium" />
                                </td>
                                <td className="whitespace-nowrap px-3 py-2">
                                  <span
                                    className={`inline-block rounded px-1.5 py-0.5 text-[11px] font-medium ${
                                      isNeg
                                        ? "bg-rose-500/10 text-rose-700 dark:text-rose-300"
                                        : "bg-emerald-500/10 text-emerald-700 dark:text-emerald-300"
                                    }`}
                                  >
                                    {formatTargetLabel(r.target, t)}
                                  </span>
                                </td>
                                <td className="px-3 py-2 text-right font-semibold text-slate-700 dark:text-slate-200">
                                  {fmtPct(r.probs.base)}
                                </td>
                                <td className={`px-3 py-2 text-right ${scenarioCellCls(r.probs.home_win, r.probs.base, isNeg)}`}>
                                  {fmtPct(r.probs.home_win)}
                                </td>
                                <td className={`px-3 py-2 text-right ${scenarioCellCls(r.probs.draw, r.probs.base, isNeg)}`}>
                                  {fmtPct(r.probs.draw)}
                                </td>
                                <td className={`px-4 py-2 text-right ${scenarioCellCls(r.probs.away_win, r.probs.base, isNeg)}`}>
                                  {fmtPct(r.probs.away_win)}
                                </td>
                              </tr>
                            );
                          })}
                        </tbody>
                      </table>
                    </div>
                  </section>
                ))}
              </div>

              {visibleCount < spotlightFiltered.length ? (
                <div className="flex justify-center">
                  <button
                    type="button"
                    onClick={() => setVisibleCount((v) => v + SPOTLIGHT_PAGE_SIZE)}
                    className="field cursor-pointer px-4 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 dark:text-slate-200 dark:hover:bg-slate-800"
                  >
                    {t("showMore")} ({spotlightFiltered.length - visibleCount})
                  </button>
                </div>
              ) : null}
            </>
          )}
        </div>
      ) : grouped.length === 0 ? <EmptyState /> : grouped.map(({ league, items }) => (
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

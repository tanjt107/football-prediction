"use client";

import { useState } from "react";
import { Crest, LeagueLogo, ProbBar, Tabs, TeamLink, expGoalRate, formatTime, matchOutcome, spiScore } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { MatchItem, TeamDetailData } from "@/lib/supabase";

function Sparkline({ points }: { points: Array<{ date: string; value: number }> }) {
  if (points.length < 2) return null;
  const vals = points.map((p) => p.value);
  const min = Math.min(...vals) - 1;
  const max = Math.max(...vals) + 1;
  const W = 560, H = 140, pad = 16;
  const x = (i: number) => pad + (i / (points.length - 1)) * (W - pad * 2);
  const y = (v: number) => H - pad - ((v - min) / (max - min || 1)) * (H - pad * 2);
  const d = points.map((p, i) => `${i === 0 ? "M" : "L"}${x(i).toFixed(1)},${y(p.value).toFixed(1)}`).join(" ");

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="h-36 w-full">
      <path d={d} fill="none" stroke="currentColor" strokeWidth="2.5" className="text-emerald-500" />
      <text x={pad} y={14} className="fill-slate-400 text-[10px]">{max.toFixed(1)}</text>
      <text x={pad} y={H - 4} className="fill-slate-400 text-[10px]">{points[0].date} ({min.toFixed(1)})</text>
      <text x={W - pad} y={H - 4} textAnchor="end" className="fill-slate-400 text-[10px]">{points[points.length - 1].date}</text>
    </svg>
  );
}

function MatchRows({ items, showScore }: { items: MatchItem[]; showScore: boolean }) {
  const { pickName } = useApp();
  return (
    <div className="divide-y divide-slate-100 dark:divide-slate-800/80">
      {items.map((m) => {
        const outcome = showScore ? matchOutcome(m.home_goals, m.away_goals) : null;
        return (
          <div key={m.id} className="grid grid-cols-1 items-center gap-3 px-4 py-2.5 md:grid-cols-[200px_1fr_160px]">
            <div className="min-w-0 space-y-0.5 text-xs text-slate-500">
              <div className="tabular-nums">{formatTime(m.kickoff_at)}</div>
              <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
                <LeagueLogo id={m.league.transfermarkt_id} name={m.league.name_en} size={14} />
                <span className="truncate">{pickName(m.league.name_en, m.league.name_zh)}</span>
              </div>
            </div>
            <div className="flex items-center gap-2 text-sm">
              <TeamLink team={m.home} size={18} reverse className="flex-1" />
              <span className="w-12 text-center font-semibold tabular-nums">
                {outcome ? `${m.home_goals} - ${m.away_goals}` : "vs"}
              </span>
              <TeamLink team={m.away} size={18} className="flex-1" />
            </div>
            <ProbBar h={m.pred?.prob_home ?? null} d={m.pred?.prob_draw ?? null} a={m.pred?.prob_away ?? null} highlight={outcome} />
          </div>
        );
      })}
    </div>
  );
}

export function TeamDetailView({ data }: { data: TeamDetailData }) {
  const { t, pickName } = useApp();
  const [range, setRange] = useState<"1y" | "3y">(data.team.type === "International" ? "3y" : "1y");
  const latest = data.history[data.history.length - 1];
  const cutoff = latest ? new Date(new Date(latest.date).getTime() - (range === "1y" ? 365 : 1100) * 86400_000).toISOString().slice(0, 10) : "";
  const chartPoints = data.history.filter((h) => h.date >= cutoff);

  return (
    <div className="space-y-5">
      <div className="card flex flex-wrap items-center justify-between gap-4 p-5">
        <div className="flex items-center gap-4">
          <Crest id={data.team.transfermarkt_id} name={data.team.name_en} size={48} />
          <div>
            <h1 className="text-xl font-bold">{pickName(data.team.name_en, data.team.name_zh)}</h1>
            <p className="text-xs text-slate-500">
              {data.team.league_en ? pickName(data.team.league_en, data.team.league_zh) : data.team.country}
            </p>
          </div>
        </div>
        {latest ? (
          <div className="flex gap-6 text-right tabular-nums">
            <div><div className="text-[11px] text-slate-400">{t("rank")}</div><div className="text-lg font-bold">#{latest.rank ?? "—"}</div></div>
            <div><div className="text-[11px] text-slate-400">{t("offence")}</div><div className="text-lg font-semibold text-emerald-500">{expGoalRate(latest.offence).toFixed(2)}</div></div>
            <div><div className="text-[11px] text-slate-400">{t("defence")}</div><div className="text-lg font-semibold text-sky-500">{expGoalRate(latest.defence).toFixed(2)}</div></div>
            <div><div className="text-[11px] text-slate-400">{t("rating")}</div><div className="text-lg font-bold">{spiScore(latest.rating_linear).toFixed(1)}</div></div>
          </div>
        ) : null}
      </div>

      {data.history.length >= 2 ? (
        <section className="card p-4">
          <div className="mb-2 flex items-center justify-between">
            <h2 className="text-sm font-semibold">{t("ratingHistory")}</h2>
            <Tabs value={range} onChange={setRange} options={[{ value: "1y", label: "1Y" }, { value: "3y", label: "3Y" }]} />
          </div>
          {chartPoints.length >= 2 ? (
            <Sparkline points={chartPoints.map((h) => ({ date: h.date, value: spiScore(h.rating_linear) }))} />
          ) : (
            <p className="py-8 text-center text-xs text-slate-400">{t("noData")}</p>
          )}
        </section>
      ) : null}

      {data.upcoming.length > 0 ? (
        <section className="card">
          <h2 className="border-b border-slate-200 bg-slate-50/80 px-4 py-2.5 text-sm font-semibold dark:border-slate-800 dark:bg-slate-900">{t("upcomingMatches")}</h2>
          <MatchRows items={data.upcoming} showScore={false} />
        </section>
      ) : null}

      {data.recent.length > 0 ? (
        <section className="card">
          <h2 className="border-b border-slate-200 bg-slate-50/80 px-4 py-2.5 text-sm font-semibold dark:border-slate-800 dark:bg-slate-900">{t("recentMatches")}</h2>
          <MatchRows items={data.recent} showScore />
        </section>
      ) : null}
    </div>
  );
}

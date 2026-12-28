"use client";

import { useMemo, useRef, useState } from "react";
import { Crest, LeagueLogo, ProbBar, TeamLink, expGoalRate, formatTime, matchOutcome, spiScore } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { MatchItem, TeamDetailData } from "@/lib/supabase";

type HistoryPoint = {
  date: string;
  ts: number;
  value: number;
  offence: number;
  defence: number;
  rank: number | null;
};

function RatingChart({ points }: { points: HistoryPoint[] }) {
  const { t } = useApp();
  const svgRef = useRef<SVGSVGElement | null>(null);
  const [hoverIdx, setHoverIdx] = useState<number | null>(null);

  if (points.length < 2) return null;

  const vals = points.map((p) => p.value);
  const minVal = Math.min(...vals);
  const maxVal = Math.max(...vals);
  const span = Math.max(maxVal - minVal, 2);
  const min = Math.max(0, minVal - span * 0.12);
  const max = Math.min(100, maxVal + span * 0.12);
  const mid = (min + max) / 2;

  const minTs = points[0].ts;
  const maxTs = points[points.length - 1].ts;
  const tsSpan = Math.max(maxTs - minTs, 1);

  const W = 640, H = 190, padL = 38, padR = 16, padT = 16, padB = 26;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const x = (ts: number) => padL + ((ts - minTs) / tsSpan) * plotW;
  const y = (v: number) => padT + plotH - ((v - min) / (max - min || 1)) * plotH;

  const coords = points.map((p) => ({ ...p, cx: x(p.ts), cy: y(p.value) }));
  const linePath = coords.map((p, i) => `${i === 0 ? "M" : "L"}${p.cx.toFixed(1)},${p.cy.toFixed(1)}`).join(" ");
  const areaPath = `${linePath} L${coords[coords.length - 1].cx.toFixed(1)},${(padT + plotH).toFixed(1)} L${coords[0].cx.toFixed(1)},${(padT + plotH).toFixed(1)} Z`;

  const updateHover = (clientX: number) => {
    const el = svgRef.current;
    if (!el) return;
    const rect = el.getBoundingClientRect();
    const relX = ((clientX - rect.left) / rect.width) * W;
    let best = 0;
    let bestDist = Infinity;
    for (let i = 0; i < coords.length; i++) {
      const dist = Math.abs(coords[i].cx - relX);
      if (dist < bestDist) {
        bestDist = dist;
        best = i;
      }
    }
    setHoverIdx(best);
  };

  const active = hoverIdx != null ? (coords[hoverIdx] ?? null) : null;
  const tooltipLeft = active ? (active.cx / W) * 100 : 0;
  const flipTooltip = tooltipLeft > 62;

  return (
    <div className="relative select-none">
      <svg
        ref={svgRef}
        viewBox={`0 0 ${W} ${H}`}
        className="h-48 w-full touch-none"
        onMouseMove={(e) => updateHover(e.clientX)}
        onMouseLeave={() => setHoverIdx(null)}
        onTouchMove={(e) => {
          if (e.touches[0]) updateHover(e.touches[0].clientX);
        }}
        onTouchEnd={() => setHoverIdx(null)}
      >
        <defs>
          <linearGradient id="ratingAreaGrad" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="rgb(16 185 129)" stopOpacity="0.22" />
            <stop offset="100%" stopColor="rgb(16 185 129)" stopOpacity="0.0" />
          </linearGradient>
        </defs>

        {[max, mid, min].map((gv, i) => {
          const gy = y(gv);
          return (
            <g key={i}>
              <line x1={padL} y1={gy} x2={W - padR} y2={gy} stroke="currentColor" strokeDasharray="3 3" className="text-slate-200 dark:text-slate-800" />
              <text x={padL - 6} y={gy + 3} textAnchor="end" className="fill-slate-400 text-[10px] tabular-nums">{gv.toFixed(1)}</text>
            </g>
          );
        })}

        <path d={areaPath} fill="url(#ratingAreaGrad)" />
        <path d={linePath} fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" className="text-emerald-500" />

        {coords.length <= 45 ? coords.map((p, i) => (
          <circle
            key={p.date}
            cx={p.cx}
            cy={p.cy}
            r={hoverIdx === i ? 4.5 : 2.2}
            className={hoverIdx === i ? "fill-emerald-500 stroke-white dark:stroke-slate-900" : "fill-emerald-500/70"}
            strokeWidth={hoverIdx === i ? 2 : 0}
          />
        )) : null}

        {active ? (
          <g>
            <line x1={active.cx} y1={padT} x2={active.cx} y2={padT + plotH} stroke="currentColor" strokeWidth="1" strokeDasharray="3 3" className="text-slate-400 dark:text-slate-500" />
            <circle cx={active.cx} cy={active.cy} r="5" className="fill-emerald-500 stroke-white dark:stroke-slate-900" strokeWidth="2" />
          </g>
        ) : null}

        <text x={padL} y={H - 6} className="fill-slate-400 text-[10px] tabular-nums">{points[0].date}</text>
        <text x={W - padR} y={H - 6} textAnchor="end" className="fill-slate-400 text-[10px] tabular-nums">{points[points.length - 1].date}</text>
      </svg>

      {active ? (
        <div
          style={{ left: `${tooltipLeft}%` }}
          className={`pointer-events-none absolute top-2 z-10 w-44 rounded-lg border border-slate-200 bg-white/95 p-2.5 text-xs shadow-lg backdrop-blur dark:border-slate-700 dark:bg-slate-900/95 ${
            flipTooltip ? "-translate-x-[calc(100%+10px)]" : "translate-x-2.5"
          }`}
        >
          <div className="flex items-center justify-between font-medium text-slate-500 dark:text-slate-400">
            <span className="tabular-nums">{active.date}</span>
            {active.rank != null ? <span className="tabular-nums">#{active.rank}</span> : null}
          </div>
          <div className="mt-1 flex items-baseline justify-between tabular-nums">
            <span className="text-slate-500">{t("rating")}</span>
            <span className="text-sm font-bold text-emerald-600 dark:text-emerald-400">{active.value.toFixed(1)}</span>
          </div>
          <div className="mt-1 flex items-center justify-between text-[11px] tabular-nums text-slate-500">
            <span>{t("offence")} <strong className="text-emerald-500">{expGoalRate(active.offence).toFixed(2)}</strong></span>
            <span>{t("defence")} <strong className="text-sky-500">{expGoalRate(active.defence).toFixed(2)}</strong></span>
          </div>
        </div>
      ) : null}
    </div>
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
  const first = data.history[0];
  const latest = data.history[data.history.length - 1];
  const minDate = first?.date ?? "";
  const maxDate = latest?.date ?? "";

  const defaultStart = useMemo(() => {
    if (!latest) return "";
    const oneYearAgo = new Date(new Date(latest.date).getTime() - 365 * 86400_000).toISOString().slice(0, 10);
    const start = minDate && oneYearAgo < minDate ? minDate : oneYearAgo;
    return data.history.filter((h) => h.date >= start).length >= 2 ? start : minDate;
  }, [data.history, latest, minDate]);

  const [startDate, setStartDate] = useState<string>(defaultStart);

  const chartPoints = useMemo<HistoryPoint[]>(
    () =>
      data.history
        .filter((h) => !startDate || h.date >= startDate)
        .map((h) => ({
          date: h.date,
          ts: new Date(h.date).getTime(),
          value: spiScore(h.rating_linear),
          offence: h.offence,
          defence: h.defence,
          rank: h.rank,
        })),
    [data.history, startDate]
  );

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
          <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
            <h2 className="text-sm font-semibold">{t("ratingHistory")}</h2>
            <div className="flex flex-wrap items-center gap-2 text-xs">
              <label className="text-slate-500" htmlFor="rating-start-date">{t("startDate")}</label>
              <input
                id="rating-start-date"
                type="date"
                value={startDate}
                min={minDate}
                max={maxDate}
                onChange={(e) => setStartDate(e.target.value)}
                className="field"
              />
              <button type="button" onClick={() => setStartDate(defaultStart)} className="field cursor-pointer font-medium">
                {t("reset1Y")}
              </button>
              <button type="button" onClick={() => setStartDate(minDate)} className="field cursor-pointer font-medium">
                {t("allHistory")}
              </button>
            </div>
          </div>
          {chartPoints.length >= 2 ? (
            <RatingChart points={chartPoints} />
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

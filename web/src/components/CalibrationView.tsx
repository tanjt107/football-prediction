"use client";

import { useState } from "react";
import { EmptyState, Tabs, formatTime } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { CalibrationRow } from "@/lib/supabase";

export function CalibrationView({ rows }: { rows: CalibrationRow[] }) {
  const { t } = useApp();
  const [period, setPeriod] = useState(rows[0]?.period ?? "90d");
  const cur = rows.find((r) => r.period === period) ?? rows[0];
  if (!cur) return <EmptyState />;

  const W = 460, H = 250, padL = 44, padB = 34, padT = 16, padR = 16;
  const sx = (v: number) => padL + v * (W - padL - padR);
  const sy = (v: number) => H - padB - v * (H - padT - padB);
  const pts = cur.bins.filter((b) => b.count > 0 && Number.isFinite(b.predicted_mean) && Number.isFinite(b.observed_rate));
  const path = pts.map((b, i) => `${i === 0 ? "M" : "L"}${sx(b.predicted_mean).toFixed(1)},${sy(b.observed_rate).toFixed(1)}`).join(" ");

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs value={cur.period} onChange={setPeriod} options={rows.map((r) => ({ value: r.period, label: r.period.toUpperCase() }))} />
        <span className="text-xs text-slate-500">{t("updatedAt")}: {formatTime(cur.updated_at)}</span>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        {[
          { label: t("matchesCount"), val: cur.matches_count.toLocaleString(), hint: "" },
          { label: "Log-loss", val: cur.log_loss.toFixed(4), hint: t("logLossHint") },
          { label: "RPS", val: cur.rps.toFixed(4), hint: t("rpsHint") },
          { label: "Brier", val: cur.brier_score.toFixed(4), hint: t("brierHint") },
          { label: t("accuracy"), val: `${(cur.accuracy * 100).toFixed(1)}%`, hint: t("accHint") },
        ].map((k) => (
          <div key={k.label} className="card p-4">
            <div className="text-xs font-medium text-slate-500">{k.label}</div>
            <div className="mt-1 text-xl font-bold tabular-nums">{k.val}</div>
            {k.hint ? <div className="mt-1 text-[11px] leading-snug text-slate-400">{k.hint}</div> : null}
          </div>
        ))}
      </div>

      <section className="card p-5">
        <h2 className="mb-3 text-sm font-semibold">{t("reliabilityCurve")}</h2>
        <svg viewBox={`0 0 ${W} ${H}`} className="h-64 w-full max-w-2xl">
          {[0, 0.25, 0.5, 0.75, 1].map((g) => (
            <g key={g}>
              <line x1={sx(0)} y1={sy(g)} x2={sx(1)} y2={sy(g)} stroke="currentColor" className="text-slate-200 dark:text-slate-800" />
              <text x={padL - 6} y={sy(g) + 3} textAnchor="end" className="fill-slate-400 text-[10px]">{Math.round(g * 100)}%</text>
              <text x={sx(g)} y={H - padB + 14} textAnchor="middle" className="fill-slate-400 text-[10px]">{Math.round(g * 100)}%</text>
            </g>
          ))}
          <line x1={sx(0)} y1={sy(0)} x2={sx(1)} y2={sy(1)} stroke="currentColor" strokeDasharray="4 4" className="text-slate-400" />
          {pts.length >= 2 ? <path d={path} fill="none" stroke="currentColor" strokeWidth="2.5" className="text-emerald-500" /> : null}
          {pts.map((b, i) => (
            <circle key={i} cx={sx(b.predicted_mean)} cy={sy(b.observed_rate)} r="4.5" className="fill-emerald-500">
              <title>{`${(b.predicted_mean * 100).toFixed(1)}% -> ${(b.observed_rate * 100).toFixed(1)}% (n=${b.count})`}</title>
            </circle>
          ))}
          <text x={(sx(0) + sx(1)) / 2} y={H - 4} textAnchor="middle" className="fill-slate-500 text-[11px]">{t("predAxis")}</text>
        </svg>
      </section>
    </div>
  );
}

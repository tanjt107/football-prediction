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

  const W = 420, H = 220, pad = 28;
  const sx = (v: number) => pad + v * (W - pad * 2);
  const sy = (v: number) => H - pad - v * (H - pad * 2);
  const pts = cur.bins.filter((b) => b.count > 0);
  const path = pts.map((b, i) => `${i === 0 ? "M" : "L"}${sx(b.predicted).toFixed(1)},${sy(b.observed).toFixed(1)}`).join(" ");

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs value={cur.period} onChange={setPeriod} options={rows.map((r) => ({ value: r.period, label: r.period.toUpperCase() }))} />
        <span className="text-xs text-slate-500">{t("updatedAt")}: {formatTime(cur.updated_at)}</span>
      </div>

      <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
        {[
          { label: t("matchesCount"), val: cur.matches_count.toLocaleString() },
          { label: "Log-loss", val: cur.log_loss.toFixed(4) },
          { label: "RPS", val: cur.rps.toFixed(4) },
          { label: "Brier", val: cur.brier_score.toFixed(4) },
          { label: t("accuracy"), val: `${(cur.accuracy * 100).toFixed(1)}%` },
        ].map((k) => (
          <div key={k.label} className="card p-4">
            <div className="text-xs text-slate-500">{k.label}</div>
            <div className="mt-1 text-xl font-bold tabular-nums">{k.val}</div>
          </div>
        ))}
      </div>

      <section className="card p-5">
        <h2 className="mb-3 text-sm font-semibold">{t("reliabilityCurve")}</h2>
        <svg viewBox={`0 0 ${W} ${H}`} className="h-56 w-full max-w-xl">
          <line x1={sx(0)} y1={sy(0)} x2={sx(1)} y2={sy(1)} stroke="currentColor" strokeDasharray="4 4" className="text-slate-400" />
          {pts.length >= 2 ? <path d={path} fill="none" stroke="currentColor" strokeWidth="2.5" className="text-emerald-500" /> : null}
          {pts.map((b, i) => (
            <circle key={i} cx={sx(b.predicted)} cy={sy(b.observed)} r="4" className="fill-emerald-500" />
          ))}
          <text x={sx(0)} y={H - 6} className="fill-slate-400 text-[10px]">0%</text>
          <text x={sx(1)} y={H - 6} textAnchor="end" className="fill-slate-400 text-[10px]">100%</text>
          <text x={4} y={sy(1) + 4} className="fill-slate-400 text-[10px]">100%</text>
        </svg>
      </section>
    </div>
  );
}

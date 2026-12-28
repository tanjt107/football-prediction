"use client";

import { useState } from "react";
import { EmptyState, Tabs, formatTime } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { CalibrationBacktestBucket, CalibrationRow } from "@/lib/supabase";

const PERIOD_ORDER = ["90d", "365d", "all"];

function fmtSigned(v: number, digits = 4, pct = false): string {
  const num = pct ? v * 100 : v;
  const sign = num > 0 ? "+" : "";
  return `${sign}${num.toFixed(digits)}${pct ? "%" : ""}`;
}

function fmtRoi(b?: CalibrationBacktestBucket): string {
  if (!b || b.flat_roi == null) return "—";
  return fmtSigned(b.flat_roi, 2, true);
}

export function CalibrationView({ rows }: { rows: CalibrationRow[] }) {
  const { t } = useApp();
  const periods = [...new Set(rows.map((r) => r.period))].sort(
    (a, b) => (PERIOD_ORDER.indexOf(a) + 1 || 99) - (PERIOD_ORDER.indexOf(b) + 1 || 99),
  );
  const [period, setPeriod] = useState(periods[0] ?? "90d");
  const activePeriod = periods.includes(period) ? period : (periods[0] ?? "90d");

  const cur =
    rows.find((r) => r.period === activePeriod && r.scope === "all") ??
    rows.find((r) => r.period === activePeriod);
  const hkjcModel = rows.find((r) => r.period === activePeriod && r.scope === "hkjc_model") ?? null;
  const hkjcMarket = rows.find((r) => r.period === activePeriod && r.scope === "hkjc_market") ?? null;

  if (!cur) return <EmptyState />;

  const W = 460, H = 250, padL = 44, padB = 34, padT = 16, padR = 16;
  const sx = (v: number) => padL + v * (W - padL - padR);
  const sy = (v: number) => H - padB - v * (H - padT - padB);
  const cleanBins = (r: CalibrationRow | null) =>
    (r?.bins ?? []).filter((b) => b.count > 0 && Number.isFinite(b.predicted_mean) && Number.isFinite(b.observed_rate));

  const modPts = cleanBins(hkjcModel ?? cur);
  const mktPts = cleanBins(hkjcMarket);
  const toPath = (pts: typeof modPts) =>
    pts.map((b, i) => `${i === 0 ? "M" : "L"}${sx(b.predicted_mean).toFixed(1)},${sy(b.observed_rate).toFixed(1)}`).join(" ");

  const meta = hkjcMarket?.meta;
  const bt = meta?.backtest;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs
          value={activePeriod}
          onChange={setPeriod}
          options={periods.map((p) => ({ value: p, label: p.toUpperCase() }))}
        />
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

      {hkjcModel && hkjcMarket ? (
        <section className="card p-5 space-y-4">
          <div className="flex flex-wrap items-baseline justify-between gap-2">
            <div>
              <h2 className="text-sm font-semibold">{t("hkjcBenchmarkTitle")}</h2>
              <p className="text-xs text-slate-500">
                {t("hkjcMatchedSub")} · n = {hkjcMarket.matches_count.toLocaleString()}
              </p>
            </div>
            {meta?.overround_had != null ? (
              <div className="flex flex-wrap gap-2 text-[11px] tabular-nums text-slate-500">
                <span className="rounded-md bg-slate-100 px-2 py-0.5 dark:bg-slate-800">
                  {t("had")} {t("avgVig")}: {(meta.overround_had * 100).toFixed(1)}%
                </span>
                {meta.overround_hdc != null ? (
                  <span className="rounded-md bg-slate-100 px-2 py-0.5 dark:bg-slate-800">
                    {t("hdc")} {t("avgVig")}: {(meta.overround_hdc * 100).toFixed(1)}%
                  </span>
                ) : null}
              </div>
            ) : null}
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm tabular-nums">
              <thead className="border-b border-slate-200 text-xs text-slate-500 dark:border-slate-800">
                <tr>
                  <th className="py-2 pr-4 font-medium" />
                  <th className="px-3 py-2 text-right font-medium">Log-loss</th>
                  <th className="px-3 py-2 text-right font-medium">RPS</th>
                  <th className="px-3 py-2 text-right font-medium">Brier</th>
                  <th className="pl-3 py-2 text-right font-medium">{t("accuracy")}</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
                <tr>
                  <td className="py-2.5 pr-4 font-medium text-emerald-600 dark:text-emerald-400">{t("modelLabel")}</td>
                  <td className="px-3 py-2.5 text-right font-semibold">{hkjcModel.log_loss.toFixed(4)}</td>
                  <td className="px-3 py-2.5 text-right">{hkjcModel.rps.toFixed(4)}</td>
                  <td className="px-3 py-2.5 text-right">{hkjcModel.brier_score.toFixed(4)}</td>
                  <td className="pl-3 py-2.5 text-right">{(hkjcModel.accuracy * 100).toFixed(1)}%</td>
                </tr>
                <tr>
                  <td className="py-2.5 pr-4 font-medium text-amber-600 dark:text-amber-400">{t("hkjcMarketLabel")}</td>
                  <td className="px-3 py-2.5 text-right font-semibold">{hkjcMarket.log_loss.toFixed(4)}</td>
                  <td className="px-3 py-2.5 text-right">{hkjcMarket.rps.toFixed(4)}</td>
                  <td className="px-3 py-2.5 text-right">{hkjcMarket.brier_score.toFixed(4)}</td>
                  <td className="pl-3 py-2.5 text-right">{(hkjcMarket.accuracy * 100).toFixed(1)}%</td>
                </tr>
                <tr className="text-xs text-slate-500">
                  <td className="py-2 pr-4">{t("deltaLabel")}</td>
                  <td className={`px-3 py-2 text-right font-medium ${hkjcModel.log_loss <= hkjcMarket.log_loss ? "text-emerald-600 dark:text-emerald-400" : "text-amber-600 dark:text-amber-400"}`}>
                    {fmtSigned(hkjcModel.log_loss - hkjcMarket.log_loss, 4)}
                  </td>
                  <td className={`px-3 py-2 text-right ${hkjcModel.rps <= hkjcMarket.rps ? "text-emerald-600 dark:text-emerald-400" : "text-amber-600 dark:text-amber-400"}`}>
                    {fmtSigned(hkjcModel.rps - hkjcMarket.rps, 4)}
                  </td>
                  <td className={`px-3 py-2 text-right ${hkjcModel.brier_score <= hkjcMarket.brier_score ? "text-emerald-600 dark:text-emerald-400" : "text-amber-600 dark:text-amber-400"}`}>
                    {fmtSigned(hkjcModel.brier_score - hkjcMarket.brier_score, 4)}
                  </td>
                  <td className={`pl-3 py-2 text-right ${hkjcModel.accuracy >= hkjcMarket.accuracy ? "text-emerald-600 dark:text-emerald-400" : "text-amber-600 dark:text-amber-400"}`}>
                    {fmtSigned(hkjcModel.accuracy - hkjcMarket.accuracy, 1, true)}
                  </td>
                </tr>
              </tbody>
            </table>
          </div>

          {bt ? (
            <div className="border-t border-slate-100 pt-4 dark:border-slate-800/80">
              <div className="mb-2.5 text-xs font-semibold text-slate-600 dark:text-slate-300">{t("backtestTitle")}</div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                {[
                  { title: t("hdc"), vig: meta?.overround_hdc, all: bt.hdc_all, lowDiv: bt.hdc_low_div },
                  { title: t("had"), vig: meta?.overround_had, all: bt.had_all, lowDiv: bt.had_low_div },
                ].map((m) => (
                  <div key={m.title} className="rounded-lg border border-slate-200/80 bg-slate-50/70 p-3.5 text-xs tabular-nums dark:border-slate-800 dark:bg-slate-900/50">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-slate-800 dark:text-slate-100">{m.title}</span>
                      {m.vig != null ? <span className="text-slate-400">{t("avgVig")} {(m.vig * 100).toFixed(1)}%</span> : null}
                    </div>
                    <div className="mt-2 grid grid-cols-3 gap-2">
                      <div>
                        <div className="text-[11px] text-slate-400">{t("betsCount")}</div>
                        <div className="mt-0.5 font-semibold">{m.all?.n?.toLocaleString() ?? "0"}</div>
                      </div>
                      <div>
                        <div className="text-[11px] text-slate-400">{t("flatRoi")}</div>
                        <div className={`mt-0.5 font-semibold ${(m.all?.flat_roi ?? 0) >= 0 ? "text-emerald-600 dark:text-emerald-400" : "text-rose-600 dark:text-rose-400"}`}>
                          {fmtRoi(m.all)}
                        </div>
                      </div>
                      <div>
                        <div className="text-[11px] text-slate-400">{t("lowDivRoi")}</div>
                        <div className={`mt-0.5 font-semibold ${(m.lowDiv?.flat_roi ?? 0) >= 0 ? "text-emerald-600 dark:text-emerald-400" : "text-rose-600 dark:text-rose-400"}`}>
                          {fmtRoi(m.lowDiv)}
                        </div>
                      </div>
                    </div>
                  </div>
                ))}
              </div>
            </div>
          ) : null}
        </section>
      ) : null}

      <section className="card p-5">
        <div className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="text-sm font-semibold">{t("reliabilityCurve")}</h2>
          <div className="flex items-center gap-4 text-xs text-slate-500">
            <span className="inline-flex items-center gap-1.5">
              <span className="inline-block h-2 w-2 rounded-full bg-emerald-500" />
              {t("modelLabel")}
            </span>
            {mktPts.length >= 2 ? (
              <span className="inline-flex items-center gap-1.5">
                <span className="inline-block h-2 w-2 rounded-full bg-amber-500" />
                {t("hkjcMarketLabel")}
              </span>
            ) : null}
          </div>
        </div>
        <svg viewBox={`0 0 ${W} ${H}`} className="h-64 w-full max-w-2xl">
          {[0, 0.25, 0.5, 0.75, 1].map((g) => (
            <g key={g}>
              <line x1={sx(0)} y1={sy(g)} x2={sx(1)} y2={sy(g)} stroke="currentColor" className="text-slate-200 dark:text-slate-800" />
              <text x={padL - 6} y={sy(g) + 3} textAnchor="end" className="fill-slate-400 text-[10px]">{Math.round(g * 100)}%</text>
              <text x={sx(g)} y={H - padB + 14} textAnchor="middle" className="fill-slate-400 text-[10px]">{Math.round(g * 100)}%</text>
            </g>
          ))}
          <line x1={sx(0)} y1={sy(0)} x2={sx(1)} y2={sy(1)} stroke="currentColor" strokeDasharray="4 4" className="text-slate-400" />
          {mktPts.length >= 2 ? (
            <path d={toPath(mktPts)} fill="none" stroke="currentColor" strokeWidth="2" strokeDasharray="5 3" className="text-amber-500/90" />
          ) : null}
          {mktPts.map((b, i) => (
            <circle key={`mkt-${i}`} cx={sx(b.predicted_mean)} cy={sy(b.observed_rate)} r="3.5" className="fill-amber-500/90">
              <title>{`HKJC ${(b.predicted_mean * 100).toFixed(1)}% -> ${(b.observed_rate * 100).toFixed(1)}% (n=${b.count})`}</title>
            </circle>
          ))}
          {modPts.length >= 2 ? <path d={toPath(modPts)} fill="none" stroke="currentColor" strokeWidth="2.5" className="text-emerald-500" /> : null}
          {modPts.map((b, i) => (
            <circle key={`mod-${i}`} cx={sx(b.predicted_mean)} cy={sy(b.observed_rate)} r="4.5" className="fill-emerald-500">
              <title>{`Model ${(b.predicted_mean * 100).toFixed(1)}% -> ${(b.observed_rate * 100).toFixed(1)}% (n=${b.count})`}</title>
            </circle>
          ))}
          <text x={(sx(0) + sx(1)) / 2} y={H - 4} textAnchor="middle" className="fill-slate-500 text-[11px]">{t("predAxis")}</text>
        </svg>
      </section>
    </div>
  );
}

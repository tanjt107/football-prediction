"use client";

import { useMemo, useState } from "react";
import { EmptyState, LeagueLogo, ProbBar, Tabs, TeamLink, formatTime } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { ValuePickItem } from "@/lib/supabase";

type SortKey = "kelly_fraction" | "edge" | "model_prob";

function formatHandicap(line: string | null, selection: string): string | null {
  if (!line) return null;
  if (selection !== "A") return line;
  return line
    .split("/")
    .map((raw) => {
      const s = raw.trim();
      const n = Number(s);
      if (!s || Number.isNaN(n) || n === 0) return s.replace(/^[+-]/, "");
      if (s.startsWith("+")) return `-${s.slice(1)}`;
      if (s.startsWith("-")) return `+${s.slice(1)}`;
      return `-${s}`;
    })
    .join("/");
}

export function ValuePicksView({ picks }: { picks: ValuePickItem[] }) {
  const { t, pickName } = useApp();
  const [market, setMarket] = useState<"ALL" | "HAD" | "HDC">("ALL");
  const [sortKey, setSortKey] = useState<SortKey>("kelly_fraction");

  const list = useMemo(() => {
    const sub = market === "ALL" ? picks : picks.filter((p) => p.market === market);
    return sub.toSorted((a, b) => b[sortKey] - a[sortKey]);
  }, [picks, market, sortKey]);

  const formatSelection = (sel: string) =>
    sel === "H" ? t("pickH") : sel === "A" ? t("pickA") : sel === "D" ? t("pickD") : sel;

  return (
    <div className="space-y-4">
      <Tabs
        value={market}
        onChange={setMarket}
        options={[{ value: "ALL", label: t("all") }, { value: "HAD", label: t("had") }, { value: "HDC", label: t("hdc") }]}
      />
      {list.length === 0 ? <EmptyState /> : (
        <div className="card overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              <tr>
                <th className="px-4 py-2.5">{t("matches")}</th>
                <th className="px-3 py-2.5 text-center">{t("expGoals")}</th>
                <th className="px-3 py-2.5 text-center">{t("winProb")}</th>
                <th className="px-3 py-2.5">{t("market")}</th>
                <th className="px-3 py-2.5">{t("selection")}</th>
                <th className="cursor-pointer px-3 py-2.5 text-right" onClick={() => setSortKey("model_prob")}>{t("modelProb")}</th>
                <th className="px-3 py-2.5 text-right">{t("hkjcOdds")}</th>
                <th className="cursor-pointer px-3 py-2.5 text-right" onClick={() => setSortKey("edge")}>{t("edge")}</th>
                <th className="cursor-pointer px-4 py-2.5 text-right" onClick={() => setSortKey("kelly_fraction")}>{t("kelly")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800/80">
              {list.map((p) => {
                const displayLine = p.market === "HDC" ? formatHandicap(p.line, p.selection) : null;
                return (
                  <tr key={`${p.match_id}-${p.market}-${p.selection}`} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-2.5">
                      <div className="flex items-center gap-1.5 text-[11px] text-slate-400">
                        <span>{formatTime(p.kickoff_at)}</span>
                        <span>·</span>
                        <LeagueLogo id={p.league.transfermarkt_id} name={p.league.name_en} size={14} />
                        <span>{pickName(p.league.name_en, p.league.name_zh)}</span>
                      </div>
                      <div className="mt-0.5 flex items-center gap-2">
                        <TeamLink team={p.home} size={18} />
                        <span className="text-xs text-slate-400">vs</span>
                        <TeamLink team={p.away} size={18} />
                      </div>
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5 text-center text-xs font-semibold text-slate-700 dark:text-slate-200">
                      {p.pred ? `${p.pred.home_exp.toFixed(2)} - ${p.pred.away_exp.toFixed(2)}` : "—"}
                    </td>
                    <td className="min-w-[140px] px-3 py-2.5">
                      <ProbBar h={p.pred?.prob_home ?? null} d={p.pred?.prob_draw ?? null} a={p.pred?.prob_away ?? null} />
                    </td>
                    <td className="whitespace-nowrap px-3 py-2.5 text-xs font-medium">{p.market === "HAD" ? t("had") : t("hdc")}</td>
                    <td className="whitespace-nowrap px-3 py-2.5 font-semibold">
                      {formatSelection(p.selection)}
                      {displayLine ? <span className="ml-1 text-xs font-medium text-slate-500 dark:text-slate-400">({displayLine})</span> : null}
                    </td>
                    <td className="px-3 py-2.5 text-right">{(p.model_prob * 100).toFixed(1)}%</td>
                    <td className="px-3 py-2.5 text-right">{p.hkjc_odds.toFixed(2)}</td>
                    <td className="px-3 py-2.5 text-right text-slate-500">+{(p.edge * 100).toFixed(1)}%</td>
                    <td className="px-4 py-2.5 text-right font-semibold text-emerald-600 dark:text-emerald-400">{(p.kelly_fraction * 100).toFixed(1)}%</td>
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

"use client";

import { useState } from "react";
import { EmptyState, Tabs, TeamLink, formatTime } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { ValuePickItem } from "@/lib/supabase";

export function ValuePicksView({ picks }: { picks: ValuePickItem[] }) {
  const { t, pickName } = useApp();
  const [market, setMarket] = useState<"ALL" | "HAD" | "HDC">("ALL");
  const list = market === "ALL" ? picks : picks.filter((p) => p.market === market);

  return (
    <div className="space-y-4">
      <Tabs
        value={market}
        onChange={setMarket}
        options={[{ value: "ALL", label: t("all") }, { value: "HAD", label: "HAD" }, { value: "HDC", label: "HDC" }]}
      />
      {list.length === 0 ? <EmptyState /> : (
        <div className="card overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              <tr>
                <th className="px-4 py-2.5">{t("matches")}</th>
                <th className="px-3 py-2.5">{t("market")}</th>
                <th className="px-3 py-2.5">{t("selection")}</th>
                <th className="px-3 py-2.5 text-right">{t("modelProb")}</th>
                <th className="px-3 py-2.5 text-right">{t("hkjcOdds")}</th>
                <th className="px-3 py-2.5 text-right">{t("edge")}</th>
                <th className="px-4 py-2.5 text-right">{t("kelly")}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800/80">
              {list.map((p) => (
                <tr key={`${p.match_id}-${p.market}-${p.selection}`} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                  <td className="px-4 py-2.5">
                    <div className="text-[11px] text-slate-400">
                      {formatTime(p.kickoff_at)} · {pickName(p.league.name_en, p.league.name_zh)}
                    </div>
                    <div className="mt-0.5 flex items-center gap-2">
                      <TeamLink team={p.home} size={18} />
                      <span className="text-xs text-slate-400">vs</span>
                      <TeamLink team={p.away} size={18} />
                    </div>
                  </td>
                  <td className="px-3 py-2.5 text-xs font-medium">{p.market}{p.line ? ` (${p.line})` : ""}</td>
                  <td className="px-3 py-2.5 font-semibold">{p.selection}</td>
                  <td className="px-3 py-2.5 text-right">{(p.model_prob * 100).toFixed(1)}%</td>
                  <td className="px-3 py-2.5 text-right">{p.hkjc_odds.toFixed(2)}</td>
                  <td className="px-3 py-2.5 text-right font-semibold text-emerald-600 dark:text-emerald-400">+{(p.edge * 100).toFixed(1)}%</td>
                  <td className="px-4 py-2.5 text-right">{(p.kelly_fraction * 100).toFixed(1)}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

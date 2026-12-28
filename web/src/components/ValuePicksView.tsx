"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { EmptyState, LeagueLogo, ProbBar, SortTh, Tabs, TeamLink, formatTime } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { ValuePickItem } from "@/lib/supabase";

type MarketFilter = "ALL" | "HAD" | "HDC" | "CHP";
type PickSortKey = "kickoff_at" | "market" | "model_prob" | "hkjc_odds" | "edge" | "kelly_fraction";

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

const MARKET_ORDER: Record<ValuePickItem["market"], number> = { HAD: 0, HDC: 1, CHP: 2 };

export function ValuePicksView({ picks }: { picks: ValuePickItem[] }) {
  const { t, pickName } = useApp();
  const [market, setMarket] = useState<MarketFilter>("ALL");
  const [sortKey, setSortKey] = useState<PickSortKey>("kelly_fraction");
  const [sortDesc, setSortDesc] = useState(true);

  const counts = useMemo(() => {
    const c = { HAD: 0, HDC: 0, CHP: 0 };
    for (const p of picks) c[p.market]++;
    return c;
  }, [picks]);

  const list = useMemo(() => {
    const sub = market === "ALL" ? picks : picks.filter((p) => p.market === market);
    return sub.toSorted((a, b) => {
      if (sortKey === "kickoff_at") {
        const ta = a.kind === "match" ? new Date(a.kickoff_at).getTime() : null;
        const tb = b.kind === "match" ? new Date(b.kickoff_at).getTime() : null;
        if (ta == null && tb == null) return b.kelly_fraction - a.kelly_fraction;
        if (ta == null) return 1;
        if (tb == null) return -1;
        const cmp = ta - tb;
        return (sortDesc ? -cmp : cmp) || b.kelly_fraction - a.kelly_fraction;
      }
      let cmp = 0;
      if (sortKey === "market") {
        cmp = MARKET_ORDER[a.market] - MARKET_ORDER[b.market];
      } else {
        cmp = a[sortKey] - b[sortKey];
      }
      return (sortDesc ? -cmp : cmp) || b.kelly_fraction - a.kelly_fraction;
    });
  }, [picks, market, sortKey, sortDesc]);

  const showMatchCols = list.some((p) => p.kind === "match");

  const onSort = (k: PickSortKey) => {
    if (sortKey === k) setSortDesc((v) => !v);
    else {
      setSortKey(k);
      setSortDesc(k !== "kickoff_at" && k !== "market");
    }
  };

  const formatMarket = (m: ValuePickItem["market"]) =>
    m === "HAD" ? t("had") : m === "HDC" ? t("hdc") : t("chp");

  const formatSelection = (sel: string) =>
    sel === "H" ? t("pickH") : sel === "A" ? t("pickA") : sel === "D" ? t("pickD") : sel;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs
          value={market}
          onChange={setMarket}
          options={[
            { value: "ALL", label: `${t("all")} (${picks.length})` },
            { value: "HAD", label: `${t("had")} (${counts.HAD})` },
            { value: "HDC", label: `${t("hdc")} (${counts.HDC})` },
            { value: "CHP", label: `${t("chp")} (${counts.CHP})` },
          ]}
        />
      </div>

      {list.length === 0 ? <EmptyState /> : (
        <div className="card overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              <tr>
                <SortTh label={t("matches")} active={sortKey === "kickoff_at"} desc={sortDesc} align="left" className="px-4" onClick={() => onSort("kickoff_at")} />
                {showMatchCols ? <th className="px-3 py-2.5 text-center">{t("expGoals")}</th> : null}
                {showMatchCols ? <th className="px-3 py-2.5 text-center">{t("winProb")}</th> : null}
                <SortTh label={t("market")} active={sortKey === "market"} desc={sortDesc} align="left" className="px-3" onClick={() => onSort("market")} />
                <th className="px-3 py-2.5">{t("selection")}</th>
                <SortTh label={t("modelProb")} active={sortKey === "model_prob"} desc={sortDesc} className="px-3" onClick={() => onSort("model_prob")} />
                <SortTh label={t("hkjcOdds")} active={sortKey === "hkjc_odds"} desc={sortDesc} className="px-3" onClick={() => onSort("hkjc_odds")} />
                <SortTh label={t("edge")} active={sortKey === "edge"} desc={sortDesc} className="px-3" onClick={() => onSort("edge")} />
                <SortTh label={t("kelly")} active={sortKey === "kelly_fraction"} desc={sortDesc} className="px-4" onClick={() => onSort("kelly_fraction")} />
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800/80">
              {list.map((p) => {
                const displayLine = p.kind === "match" && p.market === "HDC" ? formatHandicap(p.line, p.selection) : null;
                return (
                  <tr key={p.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                    <td className="px-4 py-2.5">
                      {p.kind === "champion" ? (
                        <>
                          <div className="text-[11px] text-slate-400">{p.snapshot_date}</div>
                          <Link href="/simulations" className="mt-0.5 inline-flex items-center gap-2 font-medium hover:underline">
                            <LeagueLogo id={p.league_transfermarkt_id} name={p.league_name_en} size={18} />
                            <span>{pickName(p.league_name_en, p.league_name_zh)}</span>
                          </Link>
                        </>
                      ) : (
                        <>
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
                        </>
                      )}
                    </td>
                    {showMatchCols ? (
                      <>
                        <td className="whitespace-nowrap px-3 py-2.5 text-center text-xs font-semibold text-slate-700 dark:text-slate-200">
                          {p.kind === "match" && p.pred ? `${p.pred.home_exp.toFixed(2)} - ${p.pred.away_exp.toFixed(2)}` : <span className="font-normal text-slate-400">—</span>}
                        </td>
                        <td className="min-w-[140px] px-3 py-2.5 text-center text-xs text-slate-400">
                          {p.kind === "match" ? <ProbBar h={p.pred?.prob_home ?? null} d={p.pred?.prob_draw ?? null} a={p.pred?.prob_away ?? null} /> : "—"}
                        </td>
                      </>
                    ) : null}
                    <td className="whitespace-nowrap px-3 py-2.5 text-xs font-medium">{formatMarket(p.market)}</td>
                    <td className="whitespace-nowrap px-3 py-2.5 font-semibold">
                      {p.kind === "champion" ? (
                        <TeamLink team={p.team} size={18} />
                      ) : (
                        <>
                          {formatSelection(p.selection)}
                          {displayLine ? <span className="ml-1 text-xs font-medium text-slate-500 dark:text-slate-400">({displayLine})</span> : null}
                        </>
                      )}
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

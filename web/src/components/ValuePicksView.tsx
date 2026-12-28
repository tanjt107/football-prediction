"use client";

import { useMemo, useState } from "react";
import Link from "next/link";
import { Crest, EmptyState, LeagueLogo, ProbBar, Tabs, TeamLink, formatTime } from "@/components/Ui";
import { useApp } from "@/lib/i18n";
import type { ChampionSelection, ChampionTournament, ValuePickItem } from "@/lib/supabase";

type PickSortKey = "kickoff_at" | "market" | "model_prob" | "hkjc_odds" | "edge" | "kelly_fraction";
type ChampSortKey = "team" | "odds" | "implied" | "model_prob" | "edge";

const pillCls = (active: boolean) =>
  `flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-medium transition ${
    active
      ? "border-slate-900 bg-slate-900 text-white dark:border-white dark:bg-white dark:text-slate-950"
      : "border-slate-200 bg-white text-slate-600 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
  }`;

function SortTh({
  label,
  active,
  desc,
  align = "right",
  className = "",
  onClick,
}: {
  label: string;
  active: boolean;
  desc: boolean;
  align?: "left" | "right";
  className?: string;
  onClick: () => void;
}) {
  return (
    <th
      onClick={onClick}
      className={`cursor-pointer select-none whitespace-nowrap py-2.5 transition hover:text-slate-900 dark:hover:text-white ${
        align === "right" ? "text-right" : "text-left"
      } ${active ? "text-slate-900 dark:text-white" : ""} ${className}`}
    >
      <span className={`inline-flex items-center gap-1 ${align === "right" ? "justify-end" : "justify-start"}`}>
        <span>{label}</span>
        <span className={`text-[10px] ${active ? "opacity-100" : "opacity-35"}`}>
          {active ? (desc ? "▼" : "▲") : "⇅"}
        </span>
      </span>
    </th>
  );
}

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

function ChampionOddsPanel({ championOdds }: { championOdds: ChampionTournament[] }) {
  const { t, pickName } = useApp();
  const [selectedPoolId, setSelectedPoolId] = useState(championOdds[0]?.hkjc_pool_id ?? "");
  const [selectedDate, setSelectedDate] = useState(championOdds[0]?.latest_date ?? "");
  const [sortKey, setSortKey] = useState<ChampSortKey>("odds");
  const [sortDesc, setSortDesc] = useState(false);

  const activePool = championOdds.find((c) => c.hkjc_pool_id === selectedPoolId) ?? championOdds[0];
  const activeDate = activePool && activePool.dates.includes(selectedDate) ? selectedDate : (activePool?.latest_date ?? "");
  const showModel = Boolean(activePool && activePool.is_simulated && activeDate === activePool.latest_date);
  const effectiveSortKey: ChampSortKey = !showModel && (sortKey === "model_prob" || sortKey === "edge") ? "odds" : sortKey;

  const rows = useMemo(() => {
    if (!activePool) return [];
    const items = activePool.snapshots[activeDate] ?? [];
    const getVal = (sel: ChampionSelection): number | null => {
      const isOut = sel.status === "ELIMINATED";
      if (effectiveSortKey === "odds") return !isOut && sel.odds != null ? sel.odds : null;
      if (effectiveSortKey === "implied") return !isOut && sel.odds && sel.odds > 0 ? 1 / sel.odds : null;
      if (effectiveSortKey === "model_prob") return sel.model_prob != null ? sel.model_prob : null;
      if (effectiveSortKey === "edge") return !isOut && sel.odds && sel.model_prob != null ? sel.model_prob * sel.odds - 1 : null;
      return null;
    };

    return items.toSorted((a, b) => {
      if (effectiveSortKey === "team") {
        const na = pickName(a.name_en, a.name_zh);
        const nb = pickName(b.name_en, b.name_zh);
        const cmp = na.localeCompare(nb);
        return sortDesc ? -cmp : cmp;
      }
      const va = getVal(a);
      const vb = getVal(b);
      if (va == null && vb == null) {
        return Number(a.status === "ELIMINATED") - Number(b.status === "ELIMINATED") || (a.odds ?? 99999) - (b.odds ?? 99999);
      }
      if (va == null) return 1;
      if (vb == null) return -1;
      return (sortDesc ? vb - va : va - vb) || (a.odds ?? 99999) - (b.odds ?? 99999);
    });
  }, [activePool, activeDate, effectiveSortKey, sortDesc, pickName]);

  if (!activePool) return <EmptyState />;

  const onSort = (k: ChampSortKey) => {
    if (effectiveSortKey === k) setSortDesc((v) => !v);
    else {
      setSortKey(k);
      setSortDesc(k === "implied" || k === "model_prob" || k === "edge");
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div className="flex flex-wrap gap-1.5">
          {championOdds.map((c) => (
            <button
              key={c.hkjc_pool_id}
              type="button"
              onClick={() => { setSelectedPoolId(c.hkjc_pool_id); setSelectedDate(c.latest_date); }}
              className={pillCls(c.hkjc_pool_id === activePool.hkjc_pool_id)}
            >
              <LeagueLogo id={c.transfermarkt_id} name={c.name_en} size={16} />
              <span>{pickName(c.name_en, c.name_zh)}</span>
              <span className={`rounded px-1.5 py-0.5 text-[10px] ${c.is_simulated ? "bg-emerald-500/20 text-emerald-700 dark:text-emerald-300" : "bg-amber-500/20 text-amber-700 dark:text-amber-300"}`}>
                {c.is_simulated ? t("simulatedTag") : t("notSimulatedTag")}
              </span>
            </button>
          ))}
        </div>
        <div className="flex items-center gap-2 text-xs">
          <span className="text-slate-500">{t("snapshotDate")}</span>
          <select value={activeDate} onChange={(e) => setSelectedDate(e.target.value)} className="field cursor-pointer tabular-nums">
            {activePool.dates.map((d) => <option key={d} value={d}>{d}</option>)}
          </select>
          <span className="text-slate-400 tabular-nums">({activePool.first_date} → {activePool.latest_date})</span>
        </div>
      </div>

      <div className="card overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
            <tr>
              <SortTh label={t("team")} active={effectiveSortKey === "team"} desc={sortDesc} align="left" className="px-4" onClick={() => onSort("team")} />
              <SortTh label={t("hkjcOdds")} active={effectiveSortKey === "odds"} desc={sortDesc} className="px-3" onClick={() => onSort("odds")} />
              <SortTh label={t("impliedProb")} active={effectiveSortKey === "implied"} desc={sortDesc} className="px-3" onClick={() => onSort("implied")} />
              {showModel ? <SortTh label={t("modelProb")} active={effectiveSortKey === "model_prob"} desc={sortDesc} className="px-3" onClick={() => onSort("model_prob")} /> : null}
              {showModel ? <SortTh label={t("edge")} active={effectiveSortKey === "edge"} desc={sortDesc} className="px-4" onClick={() => onSort("edge")} /> : null}
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100 tabular-nums dark:divide-slate-800/80">
            {rows.map((sel) => {
              const isOut = sel.status === "ELIMINATED";
              const implied = sel.odds && sel.odds > 0 ? 1 / sel.odds : null;
              const edge = showModel && !isOut && sel.odds && sel.model_prob != null ? sel.model_prob * sel.odds - 1 : null;
              const diff = sel.odds != null && sel.prev_odds != null ? sel.odds - sel.prev_odds : null;
              return (
                <tr key={sel.hkjc_selection_id} className={`hover:bg-slate-50/70 dark:hover:bg-slate-800/40 ${isOut ? "opacity-50" : ""}`}>
                  <td className="px-4 py-2.5">
                    <div className="flex items-center gap-2">
                      <Crest id={sel.transfermarkt_id} name={sel.name_en} size={20} />
                      {sel.team_id ? (
                        <Link href={`/teams/${sel.team_id}`} className="font-medium hover:underline">{pickName(sel.name_en, sel.name_zh)}</Link>
                      ) : (
                        <span className="font-medium">{pickName(sel.name_en, sel.name_zh)}</span>
                      )}
                      {isOut ? <span className="rounded bg-slate-200 px-1.5 py-0.5 text-[10px] text-slate-600 dark:bg-slate-800 dark:text-slate-400">{t("eliminated")}</span> : null}
                    </div>
                  </td>
                  <td className="whitespace-nowrap px-3 py-2.5 text-right font-semibold">
                    {sel.odds != null ? sel.odds.toFixed(2) : "—"}
                    {diff != null && Math.abs(diff) >= 0.01 ? (
                      <span className={`ml-1.5 text-[11px] font-medium ${diff < 0 ? "text-emerald-600 dark:text-emerald-400" : "text-rose-500"}`}>
                        {diff > 0 ? `+${diff.toFixed(2)}` : diff.toFixed(2)}
                      </span>
                    ) : null}
                  </td>
                  <td className="px-3 py-2.5 text-right text-slate-500">{implied != null && !isOut ? `${(implied * 100).toFixed(1)}%` : "—"}</td>
                  {showModel ? (
                    <td className="px-3 py-2.5 text-right font-medium">{sel.model_prob != null && sel.model_prob >= 0.001 ? `${(sel.model_prob * 100).toFixed(1)}%` : "—"}</td>
                  ) : null}
                  {showModel ? (
                    <td className={`px-4 py-2.5 text-right font-semibold ${edge != null && edge > 0.05 ? "text-emerald-600 dark:text-emerald-400" : "text-slate-400"}`}>
                      {edge != null ? `${edge >= 0 ? "+" : ""}${(edge * 100).toFixed(1)}%` : "—"}
                    </td>
                  ) : null}
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function ValuePicksView({
  picks,
  championOdds = [],
}: {
  picks: ValuePickItem[];
  championOdds?: ChampionTournament[];
}) {
  const { t, pickName } = useApp();
  const [mode, setMode] = useState<"picks" | "chp">(picks.length > 0 || championOdds.length === 0 ? "picks" : "chp");
  const [market, setMarket] = useState<"ALL" | "HAD" | "HDC">("ALL");
  const [sortKey, setSortKey] = useState<PickSortKey>("kelly_fraction");
  const [sortDesc, setSortDesc] = useState(true);

  const list = useMemo(() => {
    const sub = market === "ALL" ? picks : picks.filter((p) => p.market === market);
    return sub.toSorted((a, b) => {
      let cmp = 0;
      if (sortKey === "kickoff_at") {
        cmp = new Date(a.kickoff_at).getTime() - new Date(b.kickoff_at).getTime();
      } else if (sortKey === "market") {
        cmp = a.market.localeCompare(b.market);
      } else {
        cmp = a[sortKey] - b[sortKey];
      }
      return (sortDesc ? -cmp : cmp) || b.kelly_fraction - a.kelly_fraction;
    });
  }, [picks, market, sortKey, sortDesc]);

  const onSort = (k: PickSortKey) => {
    if (sortKey === k) setSortDesc((v) => !v);
    else {
      setSortKey(k);
      setSortDesc(k !== "kickoff_at" && k !== "market");
    }
  };

  const formatSelection = (sel: string) =>
    sel === "H" ? t("pickH") : sel === "A" ? t("pickA") : sel === "D" ? t("pickD") : sel;

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        {championOdds.length > 0 ? (
          <Tabs
            value={mode}
            onChange={setMode}
            options={[
              { value: "picks", label: `${t("matchPicks")} (${picks.length})` },
              { value: "chp", label: `${t("hkjcChampion")} (${championOdds.length})` },
            ]}
          />
        ) : null}
        {mode === "picks" ? (
          <Tabs
            value={market}
            onChange={setMarket}
            options={[{ value: "ALL", label: t("all") }, { value: "HAD", label: t("had") }, { value: "HDC", label: t("hdc") }]}
          />
        ) : null}
      </div>

      {mode === "chp" ? (
        <ChampionOddsPanel championOdds={championOdds} />
      ) : list.length === 0 ? <EmptyState /> : (
        <div className="card overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs text-slate-500 dark:border-slate-800 dark:bg-slate-900">
              <tr>
                <SortTh label={t("matches")} active={sortKey === "kickoff_at"} desc={sortDesc} align="left" className="px-4" onClick={() => onSort("kickoff_at")} />
                <th className="px-3 py-2.5 text-center">{t("expGoals")}</th>
                <th className="px-3 py-2.5 text-center">{t("winProb")}</th>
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

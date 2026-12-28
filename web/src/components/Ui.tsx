"use client";

import { useState } from "react";
import Link from "next/link";
import { useApp, type DictKey } from "@/lib/i18n";
import type { TeamRef } from "@/lib/supabase";

export function TeamLink({ team, size = 22, reverse = false, className = "" }: { team: TeamRef; size?: number; reverse?: boolean; className?: string }) {
  const { pickName } = useApp();
  return (
    <Link href={`/teams/${team.id}`} className={`flex min-w-0 items-center gap-2 font-medium hover:underline ${reverse ? "flex-row-reverse justify-start text-right" : "justify-start text-left"} ${className}`}>
      <Crest id={team.transfermarkt_id} name={team.name_en} size={size} />
      <span className="truncate">{pickName(team.name_en, team.name_zh)}</span>
    </Link>
  );
}

export const spiScore = (ratingLinear: number) => 100 / (1 + Math.exp(-ratingLinear));
export const expGoalRate = (logVal: number, avgGoal = 0.3) => Math.exp(avgGoal + logVal);

export const matchOutcome = (hg: number | null, ag: number | null): "H" | "D" | "A" | null =>
  hg == null || ag == null ? null : hg > ag ? "H" : hg < ag ? "A" : "D";

export const pillCls = (active: boolean) =>
  `flex cursor-pointer items-center gap-1.5 rounded-lg border px-2.5 py-1 text-xs font-medium transition ${
    active
      ? "border-slate-900 bg-slate-900 text-white dark:border-white dark:bg-white dark:text-slate-950"
      : "border-slate-200 bg-white text-slate-600 hover:border-slate-300 dark:border-slate-800 dark:bg-slate-900 dark:text-slate-300"
  }`;

const TARGET_LABEL_KEYS: Record<string, DictKey> = {
  title: "champ",
  winner: "champ",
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

export function formatTargetLabel(target: string, t: (k: DictKey) => string): string {
  if (target.startsWith("top:")) return `${t("topZone")}${target.slice(4)}`;
  return TARGET_LABEL_KEYS[target] ? t(TARGET_LABEL_KEYS[target]) : target.toUpperCase();
}

export function SortTh({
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

export function Tabs<T extends string>({
  options,
  value,
  onChange,
}: {
  options: Array<{ value: T; label: string }>;
  value: T;
  onChange: (v: T) => void;
}) {
  return (
    <div className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white p-1 dark:border-slate-800 dark:bg-slate-900">
      {options.map((o) => (
        <button
          key={o.value}
          type="button"
          onClick={() => onChange(o.value)}
          className={`rounded-md px-3 py-1 text-xs font-medium transition ${
            value === o.value
              ? "bg-slate-900 text-white dark:bg-white dark:text-slate-950"
              : "text-slate-600 hover:text-slate-900 dark:text-slate-400 dark:hover:text-white"
          }`}
        >
          {o.label}
        </button>
      ))}
    </div>
  );
}

export function LeagueLogo({ id, name, size = 18 }: { id: string | null; name: string; size?: number }) {
  const [failedId, setFailedId] = useState<string | null>(null);
  if (!id || failedId === id) return null;
  return (
    <img
      src={`https://img.a.transfermarkt.technology/logo/medium/${id.toLowerCase()}.png`}
      alt={name}
      width={size}
      height={size}
      loading="lazy"
      onError={() => setFailedId(id)}
      className="shrink-0 object-contain"
      style={{ width: size, height: size }}
    />
  );
}

export function Crest({ id, name, size = 22 }: { id: number | null; name: string; size?: number }) {
  const [failedId, setFailedId] = useState<number | null>(null);
  if (!id || failedId === id) {
    return (
      <span
        style={{ width: size, height: size }}
        className="inline-flex shrink-0 items-center justify-center rounded-full bg-slate-200 text-[10px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300"
      >
        {name.slice(0, 2).toUpperCase()}
      </span>
    );
  }
  return (
    <img
      src={`https://img.a.transfermarkt.technology/wappen/medium/${id}.png`}
      alt={name}
      width={size}
      height={size}
      loading="lazy"
      onError={() => setFailedId(id)}
      className="shrink-0 object-contain"
      style={{ width: size, height: size }}
    />
  );
}

export function ProbBar({
  h, d, a, highlight,
}: {
  h: number | null; d: number | null; a: number | null; highlight?: "H" | "D" | "A" | null;
}) {
  if (h == null || d == null || a == null) return <div className="text-center text-xs text-slate-400">—</div>;
  const cols = [
    { key: "H", pct: h * 100, cls: "bg-emerald-500/85" },
    { key: "D", pct: d * 100, cls: "bg-slate-400/80 dark:bg-slate-600" },
    { key: "A", pct: a * 100, cls: "bg-sky-500/85" },
  ] as const;

  return (
    <div className="w-full space-y-1">
      <div className="flex h-2 w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800">
        {cols.map((x) => (
          <div key={x.key} style={{ width: `${x.pct}%` }} className={`${x.cls} ${highlight && highlight !== x.key ? "opacity-30" : ""}`} />
        ))}
      </div>
      <div className="grid grid-cols-3 text-center text-[11px] tabular-nums">
        {cols.map((x) => (
          <span
            key={x.key}
            className={
              highlight === x.key
                ? "rounded bg-amber-400/25 px-1 font-bold text-amber-700 ring-1 ring-amber-500/50 dark:text-amber-300"
                : highlight ? "text-slate-400 dark:text-slate-500" : "font-medium text-slate-700 dark:text-slate-300"
            }
          >
            {x.pct.toFixed(0)}%
          </span>
        ))}
      </div>
    </div>
  );
}

export function EmptyState() {
  const { t } = useApp();
  return (
    <div className="rounded-xl border border-dashed border-slate-300 bg-white/60 p-10 text-center dark:border-slate-800 dark:bg-slate-900/40">
      <p className="text-base font-medium text-slate-700 dark:text-slate-200">{t("noData")}</p>
      <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{t("noDataHint")}</p>
    </div>
  );
}

export const formatTime = (iso: string) =>
  new Intl.DateTimeFormat("zh-HK", { timeZone: "Asia/Hong_Kong", month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit", hour12: false }).format(new Date(iso));

export const heatBg = (p: number) =>
  p >= 0.75 ? "bg-emerald-500/35 font-semibold text-emerald-900 dark:text-emerald-200"
    : p >= 0.45 ? "bg-emerald-500/20 text-emerald-900 dark:text-emerald-200"
    : p >= 0.2 ? "bg-emerald-500/10"
    : p > 0.001 ? "text-slate-500 dark:text-slate-400" : "";

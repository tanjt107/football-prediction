export function ProbabilityBar({
  home,
  draw,
  away,
  compact = false,
}: {
  home?: number | null;
  draw?: number | null;
  away?: number | null;
  compact?: boolean;
}) {
  if (home == null || draw == null || away == null) {
    return <span className="text-xs text-slate-400">—</span>;
  }

  const hPct = Math.round(home * 100);
  const dPct = Math.round(draw * 100);
  const aPct = Math.max(0, 100 - hPct - dPct);

  return (
    <div className="w-full min-w-[140px]">
      <div className={`flex justify-between font-mono-num ${compact ? 'text-[11px] mb-0.5' : 'text-xs mb-1'}`}>
        <span className="font-semibold text-emerald-600 dark:text-emerald-400">{hPct}%</span>
        <span className="text-slate-500 dark:text-slate-400">{dPct}%</span>
        <span className="font-semibold text-sky-600 dark:text-sky-400">{aPct}%</span>
      </div>
      <div className={`flex w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800 ${compact ? 'h-1.5' : 'h-2.5'}`}>
        <div style={{ width: `${hPct}%` }} className="bg-emerald-500" />
        <div style={{ width: `${dPct}%` }} className="bg-slate-400 dark:bg-slate-500" />
        <div style={{ width: `${aPct}%` }} className="bg-sky-500" />
      </div>
    </div>
  );
}

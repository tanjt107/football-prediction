export type MatchOutcome = 'home' | 'draw' | 'away';

export function ProbabilityBar({
  home,
  draw,
  away,
  compact = false,
  actual,
}: {
  home?: number | null;
  draw?: number | null;
  away?: number | null;
  compact?: boolean;
  actual?: MatchOutcome;
}) {
  if (home == null || draw == null || away == null) {
    return <span className="text-xs text-slate-400">—</span>;
  }

  const hPct = Math.round(home * 100);
  const dPct = Math.round(draw * 100);
  const aPct = Math.max(0, 100 - hPct - dPct);

  const items: Array<{ key: MatchOutcome; pct: number; text: string; pill: string; bar: string }> = [
    { key: 'home', pct: hPct, text: 'text-emerald-600 dark:text-emerald-400', pill: 'bg-emerald-500/15 ring-1 ring-emerald-500/40', bar: 'bg-emerald-500' },
    { key: 'draw', pct: dPct, text: 'text-slate-600 dark:text-slate-300', pill: 'bg-slate-500/15 ring-1 ring-slate-400/50', bar: 'bg-slate-400 dark:bg-slate-500' },
    { key: 'away', pct: aPct, text: 'text-sky-600 dark:text-sky-400', pill: 'bg-sky-500/15 ring-1 ring-sky-500/40', bar: 'bg-sky-500' },
  ];

  return (
    <div className="w-full min-w-[140px]">
      <div className={`flex justify-between items-center font-mono-num ${compact ? 'text-[11px] mb-1' : 'text-xs mb-1'}`}>
        {items.map((item) => {
          const hit = actual === item.key;
          const dim = actual != null && !hit;
          return (
            <span
              key={item.key}
              className={
                hit
                  ? `px-1.5 py-0.5 rounded font-bold ${item.text} ${item.pill}`
                  : dim
                  ? 'text-slate-400 dark:text-slate-600'
                  : `font-semibold ${item.text}`
              }
            >
              {item.pct}%
            </span>
          );
        })}
      </div>
      <div className={`flex w-full overflow-hidden rounded-full bg-slate-200 dark:bg-slate-800 ${compact ? 'h-1.5' : 'h-2.5'}`}>
        {items.map((item) => (
          <div
            key={item.key}
            style={{ width: `${item.pct}%` }}
            className={`${item.bar} ${actual && actual !== item.key ? 'opacity-25' : ''}`}
          />
        ))}
      </div>
    </div>
  );
}

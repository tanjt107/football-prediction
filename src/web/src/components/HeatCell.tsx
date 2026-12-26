export function HeatCell({
  value,
  tone = 'emerald',
}: {
  value?: number | null;
  tone?: 'emerald' | 'sky' | 'rose';
}) {
  const v = value ?? 0;
  const pct = v * 100;
  const label = v <= 0 ? '—' : pct < 1 ? '<1%' : pct > 99 && v < 1 ? '>99%' : `${Math.round(pct)}%`;
  const alpha = v <= 0 ? 0 : Math.min(0.85, 0.1 + v * 0.78);
  const rgb = tone === 'rose' ? '244, 63, 94' : tone === 'sky' ? '14, 165, 233' : '16, 185, 129';

  return (
    <div
      style={{ backgroundColor: alpha > 0 ? `rgba(${rgb}, ${alpha.toFixed(2)})` : undefined }}
      className={`px-2 py-1 rounded text-center font-mono-num text-xs font-semibold ${
        alpha >= 0.48 ? 'text-white' : v > 0 ? 'text-slate-900 dark:text-slate-100' : 'text-slate-400 dark:text-slate-600'
      }`}
    >
      {label}
    </div>
  );
}

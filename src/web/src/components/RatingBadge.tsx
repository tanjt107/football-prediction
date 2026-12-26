function ratingClass(rating: number): string {
  if (rating >= 85) return 'bg-emerald-500/15 text-emerald-700 dark:text-emerald-300 ring-1 ring-emerald-500/30';
  if (rating >= 75) return 'bg-teal-500/15 text-teal-700 dark:text-teal-300 ring-1 ring-teal-500/30';
  if (rating >= 65) return 'bg-sky-500/15 text-sky-700 dark:text-sky-300 ring-1 ring-sky-500/30';
  if (rating >= 50) return 'bg-amber-500/15 text-amber-700 dark:text-amber-300 ring-1 ring-amber-500/30';
  return 'bg-rose-500/15 text-rose-700 dark:text-rose-300 ring-1 ring-rose-500/30';
}

export function RatingBadge({ rating, small = false }: { rating?: number | null; small?: boolean }) {
  if (rating == null) return <span className="text-xs text-slate-400">—</span>;
  return (
    <span
      className={`inline-flex items-center justify-center rounded-md font-mono-num ${ratingClass(rating)} ${
        small ? 'px-1.5 py-0.5 text-[11px] font-semibold' : 'px-2 py-0.5 text-xs font-bold'
      }`}
    >
      {rating.toFixed(1)}
    </span>
  );
}

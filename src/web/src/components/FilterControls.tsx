import type { ReactNode } from 'react';
import { Search } from 'lucide-react';
import { useApp } from '../context/AppContext';
import { pickLocalized } from '../i18n/translations';

export interface LeagueOption {
  en: string;
  zh: string;
}

export function uniqueLeagues<T extends { league_name_en?: string | null; league_name?: string | null }>(
  items: T[]
): LeagueOption[] {
  const map = new Map<string, LeagueOption>();
  for (const item of items) {
    if (item.league_name_en && !map.has(item.league_name_en)) {
      map.set(item.league_name_en, { en: item.league_name_en, zh: item.league_name || item.league_name_en });
    }
  }
  return Array.from(map.values());
}

export function filterMatches<
  T extends { league_name_en: string; home_name: string; home_name_en: string; away_name: string; away_name_en: string }
>(items: T[], leagueFilter: string, search: string): T[] {
  const q = search.trim().toLowerCase();
  return items.filter((m) => {
    if (leagueFilter && m.league_name_en !== leagueFilter) return false;
    return !q || [m.home_name_en, m.away_name_en, m.home_name, m.away_name].some((s) => s.toLowerCase().includes(q));
  });
}

export function SearchInput({ value, onChange }: { value: string; onChange: (v: string) => void }) {
  const { t } = useApp();
  return (
    <div className="relative">
      <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
      <input
        type="text"
        value={value}
        onChange={(e) => onChange(e.target.value)}
        placeholder={t('searchPlaceholder')}
        className="pl-9 pr-3 py-1.5 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 w-44"
      />
    </div>
  );
}

export function LeagueSelect({
  leagues,
  value,
  onChange,
}: {
  leagues: LeagueOption[];
  value: string;
  onChange: (v: string) => void;
}) {
  const { lang, t } = useApp();
  return (
    <select
      value={value}
      onChange={(e) => onChange(e.target.value)}
      className="px-3 py-1.5 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
    >
      <option value="">{t('allLeagues')}</option>
      {leagues.map((lg) => (
        <option key={lg.en} value={lg.en}>
          {pickLocalized(lang, lg.en, lg.zh)}
        </option>
      ))}
    </select>
  );
}

export function DataState({ loading, empty, children }: { loading: boolean; empty: boolean; children: ReactNode }) {
  const { t } = useApp();
  if (loading) return <div className="py-16 text-center text-sm text-slate-500">{t('loading')}</div>;
  if (empty) return <div className="py-16 text-center text-sm text-slate-500">{t('noData')}</div>;
  return <>{children}</>;
}

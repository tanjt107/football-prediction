import { useEffect, useMemo, useState } from 'react';
import { api } from '../api/client';
import { Crest } from '../components/Crest';
import { LeagueSelect, SearchInput, uniqueLeagues } from '../components/FilterControls';
import { ProbabilityBar } from '../components/ProbabilityBar';
import { useApp } from '../context/AppContext';
import { pickLocalized } from '../i18n/translations';
import type { ResultMatch } from '../types/api';

const DAY_OPTIONS = [
  { value: 7, key: 'days7' as const },
  { value: 14, key: 'days14' as const },
  { value: 30, key: 'days30' as const },
  { value: 90, key: 'days90' as const },
];

export function ResultsPage() {
  const { lang, t } = useApp();
  const [days, setDays] = useState(14);
  const [results, setResults] = useState<ResultMatch[]>([]);
  const [loading, setLoading] = useState(true);
  const [leagueFilter, setLeagueFilter] = useState('');
  const [search, setSearch] = useState('');

  useEffect(() => {
    setLoading(true);
    api
      .getResults(days)
      .then(setResults)
      .catch(() => setResults([]))
      .finally(() => setLoading(false));
  }, [days]);

  const leagues = useMemo(() => uniqueLeagues(results), [results]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return results.filter((m) => {
      if (leagueFilter && m.league_name_en !== leagueFilter) return false;
      if (!q) return true;
      return [m.home_name_en, m.away_name_en, m.home_name, m.away_name].some((s) => s.toLowerCase().includes(q));
    });
  }, [results, leagueFilter, search]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <h1 className="text-2xl font-extrabold tracking-tight">{t('navResults')}</h1>

        <div className="flex flex-wrap items-center gap-2">
          <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-0.5">
            {DAY_OPTIONS.map((opt) => (
              <button
                key={opt.value}
                type="button"
                onClick={() => setDays(opt.value)}
                className={`px-2.5 py-1.5 rounded-md text-xs font-semibold cursor-pointer ${
                  days === opt.value
                    ? 'bg-emerald-500 text-white'
                    : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                {t(opt.key)}
              </button>
            ))}
          </div>
          <SearchInput value={search} onChange={setSearch} />
          <LeagueSelect leagues={leagues} value={leagueFilter} onChange={setLeagueFilter} />
        </div>
      </div>

      {loading ? (
        <div className="py-16 text-center text-sm text-slate-500">{t('loading')}</div>
      ) : filtered.length === 0 ? (
        <div className="py-16 text-center text-sm text-slate-500">{t('noData')}</div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-3 px-4">{t('league')}</th>
                <th className="py-3 px-4">{t('team')}</th>
                <th className="py-3 px-3 text-center">{t('score')}</th>
                <th className="py-3 px-3 text-center">{t('adjGoals')}</th>
                <th className="py-3 px-3 text-center">xG</th>
                <th className="py-3 px-4 w-48">{t('modelProb')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {filtered.map((m) => {
                const leagueLabel = pickLocalized(lang, m.league_name_en, m.league_name);
                const homeLabel = pickLocalized(lang, m.home_name_en, m.home_name);
                const awayLabel = pickLocalized(lang, m.away_name_en, m.away_name);

                return (
                  <tr key={m.match_id} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-3 px-4 whitespace-nowrap">
                      <div className="flex items-center gap-2">
                        <Crest transfermarktId={m.league_transfermarkt_id} name={leagueLabel} kind="league" />
                        <div>
                          <div className="font-semibold text-xs">{leagueLabel}</div>
                          <div className="text-[11px] font-mono-num text-slate-400">{m.match_date}</div>
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-4 space-y-1">
                      <div className="flex items-center gap-2">
                        <Crest transfermarktId={m.home_transfermarkt_id} name={homeLabel} />
                        <span className={m.home_goals > m.away_goals ? 'font-bold' : ''}>{homeLabel}</span>
                      </div>
                      <div className="flex items-center gap-2">
                        <Crest transfermarktId={m.away_transfermarkt_id} name={awayLabel} />
                        <span className={m.away_goals > m.home_goals ? 'font-bold' : ''}>{awayLabel}</span>
                      </div>
                    </td>
                    <td className="py-3 px-3 text-center font-mono-num font-extrabold text-base">
                      <div>{m.home_goals}</div>
                      <div>{m.away_goals}</div>
                    </td>
                    <td className="py-3 px-3 text-center font-mono-num text-xs text-slate-500">
                      <div>{m.home_adj?.toFixed(2) ?? '—'}</div>
                      <div>{m.away_adj?.toFixed(2) ?? '—'}</div>
                    </td>
                    <td className="py-3 px-3 text-center font-mono-num text-xs text-slate-500">
                      <div>{m.home_xg?.toFixed(2) ?? '—'}</div>
                      <div>{m.away_xg?.toFixed(2) ?? '—'}</div>
                    </td>
                    <td className="py-3 px-4">
                      <ProbabilityBar home={m.prob_home} draw={m.prob_draw} away={m.prob_away} compact />
                    </td>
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

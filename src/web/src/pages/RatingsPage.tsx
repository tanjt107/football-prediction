import { useEffect, useMemo, useState } from 'react';
import { ArrowDown, ArrowUp, Minus } from 'lucide-react';
import { api } from '../api/client';
import { Crest } from '../components/Crest';
import { LeagueSelect, SearchInput, uniqueLeagues } from '../components/FilterControls';
import { RatingBadge } from '../components/RatingBadge';
import { useApp } from '../context/AppContext';
import { pickLocalized } from '../i18n/translations';
import type { TeamRatingRow } from '../types/api';

export function RatingsPage() {
  const { lang, t } = useApp();
  const [teamType, setTeamType] = useState<'Club' | 'International'>('Club');
  const [rows, setRows] = useState<TeamRatingRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [leagueFilter, setLeagueFilter] = useState('');
  const [search, setSearch] = useState('');

  useEffect(() => {
    setLoading(true);
    setLeagueFilter('');
    api
      .getRatings(teamType)
      .then(setRows)
      .catch(() => setRows([]))
      .finally(() => setLoading(false));
  }, [teamType]);

  const leagues = useMemo(() => uniqueLeagues(rows), [rows]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return rows.filter((r) => {
      if (leagueFilter && r.league_name_en !== leagueFilter) return false;
      return !q || r.name_en.toLowerCase().includes(q) || r.name.toLowerCase().includes(q);
    });
  }, [rows, leagueFilter, search]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <h1 className="text-2xl font-extrabold tracking-tight">{t('navRatings')}</h1>

        <div className="flex flex-wrap items-center gap-2.5">
          <div className="inline-flex rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 p-0.5">
            {(['Club', 'International'] as const).map((type) => (
              <button
                key={type}
                type="button"
                onClick={() => setTeamType(type)}
                className={`px-3 py-1.5 rounded-md text-xs font-semibold cursor-pointer ${
                  teamType === type
                    ? 'bg-emerald-500 text-white'
                    : 'text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800'
                }`}
              >
                {type === 'Club' ? t('clubs') : t('international')}
              </button>
            ))}
          </div>
          <SearchInput value={search} onChange={setSearch} />
          {teamType === 'Club' && leagues.length > 0 && (
            <LeagueSelect leagues={leagues} value={leagueFilter} onChange={setLeagueFilter} />
          )}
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
                <th className="py-3 px-4 w-16">{t('rank')}</th>
                <th className="py-3 px-2 w-16 text-center">{t('delta7d')}</th>
                <th className="py-3 px-4">{t('team')}</th>
                {teamType === 'Club' && <th className="py-3 px-4">{t('league')}</th>}
                <th className="py-3 px-4 w-36">{t('offence')}</th>
                <th className="py-3 px-4 w-36">{t('defence')}</th>
                <th className="py-3 px-4 text-right">{t('rating')}</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {filtered.map((row) => {
                const name = pickLocalized(lang, row.name_en, row.name);
                const lgName = pickLocalized(lang, row.league_name_en, row.league_name);

                return (
                  <tr key={`${row.team_type}-${row.solver_id}`} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-3 px-4 font-mono-num font-bold text-slate-500">#{row.rank}</td>
                    <td className="py-3 px-2 text-center font-mono-num text-xs">
                      {!row.rank_7d_diff ? (
                        <Minus className="w-3 h-3 text-slate-400 inline" />
                      ) : row.rank_7d_diff > 0 ? (
                        <span className="inline-flex items-center gap-0.5 text-emerald-600 dark:text-emerald-400 font-semibold">
                          <ArrowUp className="w-3 h-3" />
                          {row.rank_7d_diff}
                        </span>
                      ) : (
                        <span className="inline-flex items-center gap-0.5 text-rose-500 font-semibold">
                          <ArrowDown className="w-3 h-3" />
                          {Math.abs(row.rank_7d_diff)}
                        </span>
                      )}
                    </td>
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2.5">
                        <Crest transfermarktId={row.transfermarkt_id} name={name} size="md" />
                        <span className="font-bold">{name}</span>
                      </div>
                    </td>
                    {teamType === 'Club' && (
                      <td className="py-3 px-4 text-xs text-slate-600 dark:text-slate-300">
                        <div className="flex items-center gap-1.5">
                          <Crest transfermarktId={row.league_transfermarkt_id} name={lgName} kind="league" />
                          <span>{lgName}</span>
                        </div>
                      </td>
                    )}
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2">
                        <span className="font-mono-num text-xs font-semibold w-9">{row.offence.toFixed(2)}</span>
                        <div className="flex-1 h-1.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                          <div style={{ width: `${Math.min(100, (row.offence / 3.2) * 100)}%` }} className="h-full bg-emerald-500" />
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-4">
                      <div className="flex items-center gap-2">
                        <span className="font-mono-num text-xs font-semibold w-9">{row.defence.toFixed(2)}</span>
                        <div className="flex-1 h-1.5 rounded-full bg-slate-200 dark:bg-slate-800 overflow-hidden">
                          <div style={{ width: `${Math.min(100, Math.max(8, ((2.8 - row.defence) / 2.4) * 100))}%` }} className="h-full bg-sky-500" />
                        </div>
                      </div>
                    </td>
                    <td className="py-3 px-4 text-right">
                      <RatingBadge rating={row.rating} />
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

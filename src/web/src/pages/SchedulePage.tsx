import { useEffect, useMemo, useState } from 'react';
import { api } from '../api/client';
import { Crest } from '../components/Crest';
import { LeagueSelect, SearchInput, uniqueLeagues } from '../components/FilterControls';
import { ProbabilityBar } from '../components/ProbabilityBar';
import { RatingBadge } from '../components/RatingBadge';
import { useApp } from '../context/AppContext';
import { pickLocalized } from '../i18n/translations';
import type { ScheduleMatch } from '../types/api';

export function SchedulePage() {
  const { lang, t } = useApp();
  const [matches, setMatches] = useState<ScheduleMatch[]>([]);
  const [loading, setLoading] = useState(true);
  const [leagueFilter, setLeagueFilter] = useState('');
  const [search, setSearch] = useState('');

  useEffect(() => {
    api
      .getSchedule()
      .then(setMatches)
      .catch(() => setMatches([]))
      .finally(() => setLoading(false));
  }, []);

  const leagues = useMemo(() => uniqueLeagues(matches), [matches]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return matches.filter((m) => {
      if (leagueFilter && m.league_name_en !== leagueFilter) return false;
      if (!q) return true;
      return [m.home_name_en, m.away_name_en, m.home_name, m.away_name].some((s) => s.toLowerCase().includes(q));
    });
  }, [matches, leagueFilter, search]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <h1 className="text-2xl font-extrabold tracking-tight">{t('navSchedule')}</h1>
        <div className="flex flex-wrap items-center gap-2.5">
          <SearchInput value={search} onChange={setSearch} />
          <LeagueSelect leagues={leagues} value={leagueFilter} onChange={setLeagueFilter} />
        </div>
      </div>

      {loading ? (
        <div className="py-16 text-center text-sm text-slate-500">{t('loading')}</div>
      ) : filtered.length === 0 ? (
        <div className="py-16 text-center text-sm text-slate-500">{t('noData')}</div>
      ) : (
        <div className="space-y-3">
          {filtered.map((m) => {
            const leagueLabel = pickLocalized(lang, m.league_name_en, m.league_name);
            const sides = [
              {
                name: pickLocalized(lang, m.home_name_en, m.home_name),
                id: m.home_transfermarkt_id,
                rating: m.home_rating,
                exp: m.home_exp,
                color: 'text-emerald-600 dark:text-emerald-400',
              },
              {
                name: pickLocalized(lang, m.away_name_en, m.away_name),
                id: m.away_transfermarkt_id,
                rating: m.away_rating,
                exp: m.away_exp,
                color: 'text-sky-600 dark:text-sky-400',
              },
            ];

            return (
              <div
                key={m.match_id}
                className="rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70 p-4"
              >
                <div className="flex items-center justify-between gap-2 pb-2.5 mb-3 border-b border-slate-100 dark:border-slate-800/80 text-xs">
                  <div className="flex items-center gap-2 font-semibold text-slate-700 dark:text-slate-200">
                    <Crest transfermarktId={m.league_transfermarkt_id} name={leagueLabel} kind="league" />
                    <span>{leagueLabel}</span>
                    {m.is_neutral && (
                      <span className="px-1.5 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-500 text-[10px]">
                        {t('neutralVenue')}
                      </span>
                    )}
                  </div>
                  <span className="font-mono-num text-slate-500 dark:text-slate-400">{m.kick_off_time} HKT</span>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 items-center">
                  <div className="lg:col-span-5 space-y-2">
                    {sides.map((s) => (
                      <div key={s.name} className="flex items-center justify-between gap-2">
                        <div className="flex items-center gap-2.5 min-w-0">
                          <Crest transfermarktId={s.id} name={s.name} size="md" />
                          <span className="font-bold text-sm sm:text-base truncate">{s.name}</span>
                        </div>
                        <div className="flex items-center gap-2 shrink-0">
                          <RatingBadge rating={s.rating} small />
                          <span className={`font-mono-num text-sm font-bold w-10 text-right ${s.color}`}>
                            {s.exp?.toFixed(2) ?? '—'}
                          </span>
                        </div>
                      </div>
                    ))}
                  </div>

                  <div className="lg:col-span-4">
                    <div className="text-[11px] font-semibold uppercase tracking-wider text-slate-400 mb-1">
                      {t('modelProb')} ({t('home')} / {t('draw')} / {t('away')})
                    </div>
                    <ProbabilityBar home={m.prob_home} draw={m.prob_draw} away={m.prob_away} />
                  </div>

                  <div className="lg:col-span-3">
                    {m.hkjc_home != null ? (
                      <div className="grid grid-cols-3 gap-1.5 text-center">
                        {[
                          { label: 'H', odd: m.hkjc_home },
                          { label: 'D', odd: m.hkjc_draw },
                          { label: 'A', odd: m.hkjc_away },
                        ].map((item) => (
                          <div
                            key={item.label}
                            className="rounded-lg bg-slate-50 dark:bg-slate-800/70 p-1.5 border border-slate-200/70 dark:border-slate-700/60"
                          >
                            <div className="text-[10px] font-semibold text-slate-400">{item.label}</div>
                            <div className="font-mono-num text-xs font-bold">{item.odd?.toFixed(2) ?? '—'}</div>
                          </div>
                        ))}
                      </div>
                    ) : (
                      <div className="text-xs text-slate-400 text-right">{t('hkjcOdds')}: —</div>
                    )}
                  </div>
                </div>
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}

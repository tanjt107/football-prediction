import { useEffect, useMemo, useState } from 'react';
import { api } from '../api/client';
import { Crest } from '../components/Crest';
import { HeatCell } from '../components/HeatCell';
import { RatingBadge } from '../components/RatingBadge';
import { useApp } from '../context/AppContext';
import { formatRoundLabel, pickLocalized, type Lang } from '../i18n/translations';
import type { SimulationDetailResponse, SimulationRow, SimulationSummary } from '../types/api';

interface SimColumn {
  key: string;
  label: string;
  tone: 'emerald' | 'sky' | 'rose';
  getValue: (row: SimulationRow) => number;
}

function buildColumns(detail: SimulationDetailResponse, lang: Lang): SimColumn[] {
  if (detail.round_columns.length > 0) {
    return detail.round_columns.map((col) => ({
      key: col,
      label: formatRoundLabel(col, lang),
      tone: col.includes('releg') ? 'rose' : col.includes('top') ? 'sky' : 'emerald',
      getValue: (r) => r.rounds[col] ?? 0,
    }));
  }

  const sumPos = (r: SimulationRow, keys: number[]) =>
    keys.reduce((acc, k) => acc + (r.positions[`_${k}`] ?? 0), 0);

  const cols: SimColumn[] = [
    { key: '_1', label: formatRoundLabel('champion', lang), tone: 'emerald', getValue: (r) => r.positions._1 ?? 0 },
  ];
  if (detail.position_count >= 10) {
    const n = detail.position_count;
    cols.push(
      { key: 'top4', label: formatRoundLabel('top_4', lang), tone: 'sky', getValue: (r) => sumPos(r, [1, 2, 3, 4]) },
      { key: 'releg', label: formatRoundLabel('relegation', lang), tone: 'rose', getValue: (r) => sumPos(r, [n, n - 1, n - 2]) }
    );
  }
  return cols;
}

export function SimulationsPage() {
  const { lang, t } = useApp();
  const [list, setList] = useState<SimulationSummary[]>([]);
  const [selectedKey, setSelectedKey] = useState('');
  const [detail, setDetail] = useState<SimulationDetailResponse | null>(null);
  const [groupFilter, setGroupFilter] = useState('');
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    api
      .listSimulations()
      .then((items) => {
        setList(items);
        if (items.length > 0) setSelectedKey(items[0].league_key);
        else setLoading(false);
      })
      .catch(() => {
        setList([]);
        setLoading(false);
      });
  }, []);

  useEffect(() => {
    if (!selectedKey) return;
    setLoading(true);
    setGroupFilter('');
    api
      .getSimulation(selectedKey)
      .then(setDetail)
      .catch(() => setDetail(null))
      .finally(() => setLoading(false));
  }, [selectedKey]);

  const groups = useMemo(
    () => Array.from(new Set(detail?.rows.map((r) => r.group).filter(Boolean) as string[])).sort(),
    [detail]
  );

  const rows = useMemo(
    () => (detail ? (groupFilter ? detail.rows.filter((r) => r.group === groupFilter) : detail.rows) : []),
    [detail, groupFilter]
  );

  const columns = useMemo(() => (detail ? buildColumns(detail, lang) : []), [detail, lang]);

  return (
    <div className="space-y-5">
      <div className="flex flex-col md:flex-row md:items-end justify-between gap-4">
        <h1 className="text-2xl font-extrabold tracking-tight">{t('navSimulations')}</h1>
        {groups.length > 0 && (
          <select
            value={groupFilter}
            onChange={(e) => setGroupFilter(e.target.value)}
            className="px-3 py-1.5 text-sm rounded-lg border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900"
          >
            <option value="">{t('allGroups')}</option>
            {groups.map((g) => (
              <option key={g} value={g}>{g}</option>
            ))}
          </select>
        )}
      </div>

      <div className="flex flex-wrap gap-2">
        {list.map((sim) => {
          const active = sim.league_key === selectedKey;
          const label = pickLocalized(lang, sim.name_en, sim.name);
          return (
            <button
              key={sim.league_key}
              type="button"
              onClick={() => setSelectedKey(sim.league_key)}
              className={`inline-flex items-center gap-2 px-3 py-1.5 rounded-lg text-xs font-semibold border cursor-pointer ${
                active
                  ? 'border-emerald-500 bg-emerald-500/15 text-emerald-700 dark:text-emerald-300'
                  : 'border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-slate-600 dark:text-slate-300'
              }`}
            >
              <Crest transfermarktId={sim.transfermarkt_id} name={label} kind="league" />
              <span>{label}</span>
            </button>
          );
        })}
      </div>

      {loading ? (
        <div className="py-16 text-center text-sm text-slate-500">{t('loading')}</div>
      ) : !detail ? (
        <div className="py-16 text-center text-sm text-slate-500">{t('noData')}</div>
      ) : (
        <div className="overflow-x-auto rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900/70">
          <table className="w-full text-sm">
            <thead>
              <tr className="border-b border-slate-200 dark:border-slate-800 text-left text-xs font-semibold uppercase tracking-wider text-slate-500">
                <th className="py-3 px-4 w-12">#</th>
                <th className="py-3 px-4">{t('team')}</th>
                {groups.length > 0 && <th className="py-3 px-3">Group</th>}
                <th className="py-3 px-3 text-center">{t('rating')}</th>
                <th className="py-3 px-3 text-right">{t('projGd')}</th>
                <th className="py-3 px-3 text-right">{t('projPts')}</th>
                {columns.map((col) => (
                  <th key={col.key} className="py-3 px-2 text-center w-20">{col.label}</th>
                ))}
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 dark:divide-slate-800/80">
              {rows.map((r, idx) => {
                const name = pickLocalized(lang, r.name_en, r.name);
                return (
                  <tr key={`${r.name_en}-${idx}`} className="hover:bg-slate-50 dark:hover:bg-slate-800/40">
                    <td className="py-2.5 px-4 font-mono-num text-xs text-slate-400 font-semibold">{idx + 1}</td>
                    <td className="py-2.5 px-4">
                      <div className="flex items-center gap-2.5">
                        <Crest transfermarktId={r.transfermarkt_id} name={name} />
                        <span className="font-semibold">{name}</span>
                      </div>
                    </td>
                    {groups.length > 0 && <td className="py-2.5 px-3 text-xs font-mono-num text-slate-500">{r.group || '—'}</td>}
                    <td className="py-2.5 px-3 text-center"><RatingBadge rating={r.rating} small /></td>
                    <td className="py-2.5 px-3 text-right font-mono-num text-xs">
                      {r.projected_gd != null ? `${r.projected_gd > 0 ? '+' : ''}${r.projected_gd.toFixed(1)}` : '—'}
                    </td>
                    <td className="py-2.5 px-3 text-right font-mono-num font-bold">
                      {r.projected_points?.toFixed(1) ?? '—'}
                    </td>
                    {columns.map((col) => (
                      <td key={col.key} className="py-2 px-1.5">
                        <HeatCell value={col.getValue(r)} tone={col.tone} />
                      </td>
                    ))}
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

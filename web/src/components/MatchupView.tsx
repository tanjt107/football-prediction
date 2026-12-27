"use client";

import { useMemo, useState } from "react";
import { Crest, EmptyState, ProbBar, Tabs, heatBg } from "@/components/Ui";
import { expectedGoals, simulateMatchup } from "@/lib/dixonColes";
import { useApp } from "@/lib/i18n";
import type { RankingsData } from "@/lib/supabase";

export function MatchupView({ data }: { data: RankingsData }) {
  const { t, pickName } = useApp();
  const [teamType, setTeamType] = useState<"Club" | "International">("Club");
  const group = data[teamType];
  const teams = group.rows;
  const [homeId, setHomeId] = useState<number>(teams[0]?.team_id ?? 0);
  const [awayId, setAwayId] = useState<number>(teams[1]?.team_id ?? 0);
  const [isNeutral, setIsNeutral] = useState(false);

  const onType = (next: "Club" | "International") => {
    setTeamType(next);
    const list = data[next].rows;
    setHomeId(list[0]?.team_id ?? 0);
    setAwayId(list[1]?.team_id ?? 0);
  };

  const home = teams.find((x) => x.team_id === homeId) ?? teams[0];
  const away = teams.find((x) => x.team_id === awayId) ?? teams[1];

  const sim = useMemo(() => {
    if (!home || !away) return null;
    const [he, ae] = expectedGoals(group.avg_goal, group.home_adv, home.offence, home.defence, away.offence, away.defence, isNeutral);
    return { he, ae, ...simulateMatchup(he, ae, group.rho) };
  }, [home, away, group, isNeutral]);

  if (!home || !away || !sim) return <EmptyState />;

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs
          value={teamType}
          onChange={onType}
          options={[{ value: "Club", label: t("club") }, { value: "International", label: t("international") }]}
        />
        <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
          <input type="checkbox" checked={isNeutral} onChange={(e) => setIsNeutral(e.target.checked)} />
          {t("neutral")}
        </label>
      </div>

      <div className="card grid gap-4 p-5 md:grid-cols-2">
        {([
          { label: t("home"), val: home.team_id, set: setHomeId, team: home },
          { label: t("away"), val: away.team_id, set: setAwayId, team: away },
        ] as const).map((side) => (
          <div key={side.label} className="space-y-2">
            <label className="text-xs font-medium text-slate-500">{side.label}</label>
            <div className="flex items-center gap-2.5">
              <Crest id={side.team.transfermarkt_id} name={side.team.name_en} size={28} />
              <select value={side.val} onChange={(e) => side.set(Number(e.target.value))} className="field flex-1 text-sm">
                {teams.map((tm) => (
                  <option key={tm.team_id} value={tm.team_id}>
                    #{tm.rank} {pickName(tm.name_en, tm.name_zh)}
                  </option>
                ))}
              </select>
            </div>
          </div>
        ))}
      </div>

      <div className="card space-y-4 p-5">
        <div className="grid grid-cols-3 gap-4 text-center tabular-nums">
          <div>
            <div className="text-xs text-slate-400">{t("expGoals")}</div>
            <div className="text-xl font-bold">{sim.he.toFixed(2)} - {sim.ae.toFixed(2)}</div>
          </div>
          <div>
            <div className="text-xs text-slate-400">{t("over25")}</div>
            <div className="text-xl font-bold">{(sim.over25 * 100).toFixed(1)}%</div>
          </div>
          <div>
            <div className="text-xs text-slate-400">{t("btts")}</div>
            <div className="text-xl font-bold">{(sim.btts * 100).toFixed(1)}%</div>
          </div>
        </div>
        <ProbBar h={sim.probHome} d={sim.probDraw} a={sim.probAway} />
      </div>

      <section className="card p-5">
        <h2 className="mb-3 text-sm font-semibold">{t("scoreHeatmap")}</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-center text-xs tabular-nums">
            <thead>
              <tr className="text-slate-400">
                <th className="p-2 text-left">{pickName(home.name_en, home.name_zh)} \ {pickName(away.name_en, away.name_zh)}</th>
                {[0, 1, 2, 3, 4, 5].map((g) => <th key={g} className="p-2">{g}</th>)}
              </tr>
            </thead>
            <tbody>
              {sim.grid.map((row, hg) => (
                <tr key={hg} className="border-t border-slate-100 dark:border-slate-800/80">
                  <td className="p-2 text-left font-semibold text-slate-500">{hg}</td>
                  {row.map((p, ag) => (
                    <td key={ag} className={`p-2 ${heatBg(p * 4)}`}>
                      {p >= 0.005 ? `${(p * 100).toFixed(1)}%` : "—"}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

"use client";

import { useMemo, useState } from "react";
import { Crest, EmptyState, ProbBar, Tabs, heatBg, spiScore } from "@/components/Ui";
import { expectedGoals, simulateMatchup } from "@/lib/dixonColes";
import { useApp } from "@/lib/i18n";
import type { RankingsData } from "@/lib/supabase";

export function MatchupView({ data }: { data: RankingsData }) {
  const { t, pickName } = useApp();
  const [teamType, setTeamType] = useState<"Club" | "International">("Club");
  const [homeLeague, setHomeLeague] = useState("");
  const [awayLeague, setAwayLeague] = useState("");
  const group = data[teamType];
  const allTeams = useMemo(
    () => (teamType === "Club" ? group.rows.filter((r) => r.league_en !== null) : group.rows),
    [group.rows, teamType]
  );

  const leagues = useMemo(() => {
    const map = new Map<string, { label: string; order: number }>();
    for (const r of allTeams) {
      if (!r.league_en) continue;
      if (!map.has(r.league_en)) map.set(r.league_en, { label: pickName(r.league_en, r.league_zh), order: r.league_order });
    }
    return [...map.entries()]
      .sort((a, b) => a[1].order - b[1].order || a[1].label.localeCompare(b[1].label))
      .map(([k, v]) => [k, v.label] as const);
  }, [allTeams, pickName]);

  const homeList = useMemo(() => (homeLeague ? allTeams.filter((r) => r.league_en === homeLeague) : allTeams), [allTeams, homeLeague]);
  const awayList = useMemo(() => (awayLeague ? allTeams.filter((r) => r.league_en === awayLeague) : allTeams), [allTeams, awayLeague]);

  const [homeId, setHomeId] = useState<number>(allTeams[0]?.team_id ?? 0);
  const [awayId, setAwayId] = useState<number>(allTeams[1]?.team_id ?? 0);
  const [isNeutral, setIsNeutral] = useState(false);

  const onType = (next: "Club" | "International") => {
    setTeamType(next);
    setHomeLeague("");
    setAwayLeague("");
    const list = data[next].rows;
    setHomeId(list[0]?.team_id ?? 0);
    setAwayId(list[1]?.team_id ?? 0);
  };

  const home = homeList.find((x) => x.team_id === homeId) ?? homeList[0];
  const away = awayList.find((x) => x.team_id === awayId) ?? awayList[1] ?? awayList[0];

  const sim = useMemo(() => {
    if (!home || !away) return null;
    const [he, ae] = expectedGoals(group.avg_goal, group.home_adv, home.offence, home.defence, away.offence, away.defence, isNeutral);
    return { he, ae, ...simulateMatchup(he, ae, group.rho) };
  }, [home, away, group, isNeutral]);

  if (!home || !away || !sim) return <EmptyState />;

  const sides = [
    { label: t("home"), lg: homeLeague, setLg: setHomeLeague, list: homeList, val: home.team_id, set: setHomeId, team: home },
    { label: t("away"), lg: awayLeague, setLg: setAwayLeague, list: awayList, val: away.team_id, set: setAwayId, team: away },
  ];

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <Tabs value={teamType} onChange={onType} options={[{ value: "Club", label: t("club") }, { value: "International", label: t("international") }]} />
        <label className="flex items-center gap-2 text-xs text-slate-600 dark:text-slate-300">
          <input type="checkbox" checked={isNeutral} onChange={(e) => setIsNeutral(e.target.checked)} />
          {t("neutral")}
        </label>
      </div>

      <div className="card grid gap-4 p-5 md:grid-cols-2">
        {sides.map((s) => (
          <div key={s.label} className="space-y-2">
            <label className="text-xs font-medium text-slate-500">{s.label}</label>
            {teamType === "Club" ? (
              <select
                value={s.lg}
                onChange={(e) => {
                  const lg = e.target.value;
                  s.setLg(lg);
                  const next = lg ? allTeams.filter((r) => r.league_en === lg) : allTeams;
                  if (next[0]) s.set(next[0].team_id);
                }}
                className="field w-full"
              >
                <option value="">{t("allLeagues")}</option>
                {leagues.map(([k, lbl]) => <option key={k} value={k}>{lbl}</option>)}
              </select>
            ) : null}
            <div className="flex items-center gap-2.5">
              <Crest id={s.team.transfermarkt_id} name={s.team.name_en} size={28} />
              <select value={s.val} onChange={(e) => s.set(Number(e.target.value))} className="field flex-1 text-sm">
                {s.list.map((tm) => (
                  <option key={tm.team_id} value={tm.team_id}>
                    #{tm.rank} {pickName(tm.name_en, tm.name_zh)} ({spiScore(tm.rating_linear).toFixed(1)})
                  </option>
                ))}
              </select>
            </div>
          </div>
        ))}
      </div>

      <div className="card space-y-4 p-5">
        <div className="grid grid-cols-3 gap-4 text-center tabular-nums">
          <div><div className="text-xs text-slate-400">{t("expGoals")}</div><div className="text-xl font-bold">{sim.he.toFixed(2)} - {sim.ae.toFixed(2)}</div></div>
          <div><div className="text-xs text-slate-400">{t("over25")}</div><div className="text-xl font-bold">{(sim.over25 * 100).toFixed(1)}%</div></div>
          <div><div className="text-xs text-slate-400">{t("btts")}</div><div className="text-xl font-bold">{(sim.btts * 100).toFixed(1)}%</div></div>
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
                  {row.map((p, ag) => <td key={ag} className={`p-2 ${heatBg(p * 4)}`}>{p >= 0.005 ? `${(p * 100).toFixed(1)}%` : "—"}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
    </div>
  );
}

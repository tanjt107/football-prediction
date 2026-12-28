import { createClient, type SupabaseClient } from "@supabase/supabase-js";

export type TeamRef = { id: number; name_en: string; name_zh: string | null; transfermarkt_id: number | null };
export type LeagueRef = { id: number; name_en: string; name_zh: string | null; type: "Club" | "International"; country: string; hkjc_id: string | null; display_order: number; transfermarkt_id: string | null };
export type PredRef = { is_prematch: boolean; home_exp: number; away_exp: number; prob_home: number; prob_draw: number; prob_away: number };
export type OddsRef = { had_h: number | null; had_d: number | null; had_a: number | null; hdc_line: string | null; hdc_h: number | null; hdc_a: number | null };
export type ScenarioProbs = { base: number; home_win: number; draw: number; away_win: number };
export type ImportanceRef = {
  max_drama: number;
  home_drama: number;
  away_drama: number;
  home_swing: number;
  away_swing: number;
  home_target: string | null;
  away_target: string | null;
  home_probs: ScenarioProbs | null;
  away_probs: ScenarioProbs | null;
};
export type MatchItem = { id: number; kickoff_at: string; is_neutral: boolean; home_goals: number | null; away_goals: number | null; league: LeagueRef; home: TeamRef; away: TeamRef; pred: PredRef | null; odds: OddsRef | null; importance: ImportanceRef | null };
export type RankingRow = { team_id: number; solver_id: string; rank: number; prev_rank: number | null; name_en: string; name_zh: string | null; transfermarkt_id: number | null; league_en: string | null; league_zh: string | null; league_order: number; country: string; offence: number; defence: number; rating_linear: number; prev_rating_linear: number | null };
export type RankingsGroup = { updated_at: string | null; compare_days: number | null; avg_goal: number; home_adv: number; rho: number; rows: RankingRow[] };
export type RankingsData = Record<"Club" | "International", RankingsGroup>;
export type SimulationRow = { team_id: number; group: string | null; name_en: string; name_zh: string | null; transfermarkt_id: number | null; rating_linear: number | null; expected_points: number; expected_gd: number; positions: Record<string, number>; rounds: Record<string, number> };
export type SimulationLeague = { league_id: number; name_en: string; name_zh: string | null; transfermarkt_id: string | null; display_order: number; position_count: number; round_columns: string[]; top_spots: number; playoff_spots: number; relegation_spots: number; rel_playoff_spots: number; updated_at: string; rows: SimulationRow[] };
export type TeamDetailData = { team: TeamRef & { type: "Club" | "International"; country: string; league_en: string | null; league_zh: string | null }; history: Array<{ date: string; rating_linear: number; offence: number; defence: number; rank: number | null }>; recent: MatchItem[]; upcoming: MatchItem[] };
export type CalibrationBacktestBucket = { n: number; flat_roi: number | null; kelly_yield: number | null };
export type CalibrationMeta = {
  overround_had?: number | null;
  overround_hdc?: number | null;
  blend_weight?: number | null;
  blend_log_loss?: number | null;
  backtest?: {
    had_all?: CalibrationBacktestBucket;
    had_low_div?: CalibrationBacktestBucket;
    hdc_all?: CalibrationBacktestBucket;
    hdc_low_div?: CalibrationBacktestBucket;
  };
};
export type CalibrationRow = {
  period: string;
  scope: string;
  matches_count: number;
  log_loss: number;
  rps: number;
  brier_score: number;
  accuracy: number;
  bins: Array<{ predicted_mean: number; observed_rate: number; count: number }>;
  meta: CalibrationMeta | null;
  updated_at: string;
};
export type MatchValuePick = {
  kind: "match";
  id: string;
  match_id: number;
  market: "HAD" | "HDC";
  selection: string;
  line: string | null;
  model_prob: number;
  market_prob: number | null;
  overround: number | null;
  divergence: number | null;
  is_divergence_alert: boolean;
  hkjc_odds: number;
  edge: number;
  kelly_fraction: number;
  kickoff_at: string;
  league: LeagueRef;
  home: TeamRef;
  away: TeamRef;
  pred: PredRef | null;
};
export type ChampionValuePick = {
  kind: "champion";
  id: string;
  market: "CHP";
  snapshot_date: string;
  league_id: number;
  league_name_en: string;
  league_name_zh: string | null;
  league_transfermarkt_id: string | null;
  team: TeamRef;
  model_prob: number;
  market_prob: number | null;
  overround: number | null;
  divergence: number | null;
  is_divergence_alert: boolean;
  hkjc_odds: number;
  edge: number;
  kelly_fraction: number;
};
export type ValuePickItem = MatchValuePick | ChampionValuePick;

const one = <T,>(v: T | T[] | null | undefined): T | null => (Array.isArray(v) ? (v[0] ?? null) : (v ?? null));
const EMPTY_GROUP = (avg_goal: number): RankingsGroup => ({ updated_at: null, compare_days: null, avg_goal, home_adv: 0.14, rho: -0.05, rows: [] });
const PERIOD_ORDER = ["90d", "365d", "all"];

export function getSupabase(): SupabaseClient | null {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY || process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  return url && key ? createClient(url, key, { auth: { persistSession: false } }) : null;
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
async function fetchAll<T = any>(build: (from: number, to: number) => any): Promise<T[]> {
  const out: T[] = [];
  for (let from = 0; from < 10_000; from += 1000) {
    const batch = ((await build(from, from + 999)).data ?? []) as T[];
    out.push(...batch);
    if (batch.length < 1000) break;
  }
  return out;
}

const MATCH_CORE_SELECT = `
  league:leagues(id, name_en, name_zh, type, country, hkjc_id, display_order, transfermarkt_id),
  home:teams!matches_home_team_id_fkey(id, name_en, name_zh, transfermarkt_id),
  away:teams!matches_away_team_id_fkey(id, name_en, name_zh, transfermarkt_id),
  match_predictions(is_prematch, home_exp, away_exp, prob_home, prob_draw, prob_away)
`;

const MATCH_SELECT = `
  id, kickoff_at, is_neutral, home_goals, away_goals,
  ${MATCH_CORE_SELECT},
  hkjc_odds(had_h, had_d, had_a, hdc_line, hdc_h, hdc_a),
  match_importance(max_drama, home_drama, away_drama, home_swing, away_swing, home_target, away_target, home_probs, away_probs)
`;

const VALUE_MIN_EDGE = 0.03;
const VALUE_MIN_KELLY = 0.005;
const KELLY_SCALE = 0.25;
const KELLY_MAX_STAKE = 0.05;
const DIV_SHRINK_CAP = 0.10;
const DIV_SHRINK_TAIL = 0.20;
const DIV_ALERT_THRESHOLD = 0.12;

function shrinkDivergence(modelProb: number, marketProb: number | null): number {
  if (marketProb == null) return modelProb;
  const div = modelProb - marketProb;
  if (div <= DIV_SHRINK_CAP) return modelProb;
  return Math.min(0.999, marketProb + DIV_SHRINK_CAP + DIV_SHRINK_TAIL * (div - DIV_SHRINK_CAP));
}

function kellyValue(prob: number, odds: number, marketProb: number | null = null): { edge: number; kelly: number } | null {
  if (!(odds > 1) || !(prob > 0 && prob < 1)) return null;
  const rawEdge = prob * odds - 1;
  const effProb = shrinkDivergence(prob, marketProb);
  const effEdge = effProb * odds - 1;
  const kelly = Math.min(KELLY_MAX_STAKE, (effEdge / (odds - 1)) * KELLY_SCALE);
  return rawEdge > VALUE_MIN_EDGE && effEdge > VALUE_MIN_EDGE && kelly >= VALUE_MIN_KELLY ? { edge: rawEdge, kelly } : null;
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
function mapMatchRow(r: any, prematch: boolean): MatchItem | null {
  const league = one<LeagueRef>(r.league), home = one<TeamRef>(r.home), away = one<TeamRef>(r.away);
  if (!league || !home || !away) return null;
  const preds = (r.match_predictions ?? []) as PredRef[];
  return {
    id: r.id, kickoff_at: r.kickoff_at, is_neutral: r.is_neutral, home_goals: r.home_goals, away_goals: r.away_goals,
    league, home, away,
    pred: preds.find((p) => p.is_prematch === prematch) ?? preds[0] ?? null,
    odds: (r.hkjc_odds?.[0] as OddsRef | undefined) ?? null,
    importance: one<ImportanceRef>(r.match_importance),
  };
}

// eslint-disable-next-line @typescript-eslint/no-explicit-any
const mapMatches = (rows: any[] | null | undefined, prematch: boolean): MatchItem[] =>
  (rows ?? []).map((r) => mapMatchRow(r, prematch)).filter((m): m is MatchItem => m !== null);

async function queryMatches(opts: { status: string; from: string; to: string; asc: boolean; prematch: boolean }): Promise<MatchItem[]> {
  const sb = getSupabase();
  if (!sb) return [];
  const { data } = await sb.from("matches").select(MATCH_SELECT)
    .eq("status", opts.status).gte("kickoff_at", opts.from).lte("kickoff_at", opts.to)
    .order("kickoff_at", { ascending: opts.asc }).limit(400);
  return mapMatches(data, opts.prematch);
}

export const getUpcomingMatches = () => {
  const now = Date.now();
  return queryMatches({ status: "incomplete", from: new Date(now - 3 * 3600_000).toISOString(), to: new Date(now + 14 * 86400_000).toISOString(), asc: true, prematch: false });
};

export const getResults = (from: string, to: string) => queryMatches({ status: "complete", from, to, asc: false, prematch: true });

async function fetchRankingsByType(sb: SupabaseClient, type: "Club" | "International"): Promise<RankingsGroup> {
  const fallback = EMPTY_GROUP(type === "Club" ? 0.3 : 0.25);
  const { data: run } = await sb.from("solver_runs").select("id, as_of, rho").eq("team_type", type).order("as_of", { ascending: false }).limit(1).maybeSingle();
  if (!run) return fallback;

  const targetIso = new Date(new Date(run.as_of as string).getTime() - (type === "Club" ? 7 : 30) * 86400_000).toISOString();
  const [ratings, teams, { data: lgs }, { data: prevRun }] = await Promise.all([
    fetchAll((a, b) => sb.from("team_ratings").select("solver_id, offence, defence, rating_linear, rank").eq("run_id", run.id).eq("team_type", type).not("rank", "is", null).order("rank").range(a, b)),
    fetchAll((a, b) => sb.from("teams").select("id, solver_id, name_en, name_zh, country, transfermarkt_id, league:leagues(name_en, name_zh, display_order)").eq("type", type).eq("in_team_rating", true).order("id").range(a, b)),
    sb.from("league_ratings").select("avg_goal, home_adv").eq("run_id", run.id),
    sb.from("solver_runs").select("id, as_of").eq("team_type", type).lte("as_of", targetIso).order("as_of", { ascending: false }).limit(1).maybeSingle(),
  ]);

  const prevRatings = prevRun
    ? await fetchAll((a, b) => sb.from("team_ratings").select("solver_id, rating_linear, rank").eq("run_id", prevRun.id).eq("team_type", type).order("solver_id").range(a, b))
    : [];
  const prevBySolver = new Map(prevRatings.map((pr) => [String(pr.solver_id), { rating_linear: Number(pr.rating_linear), rank: pr.rank != null ? Number(pr.rank) : null }]));
  const compareDays = prevRun ? Math.max(1, Math.round((new Date(run.as_of as string).getTime() - new Date(prevRun.as_of as string).getTime()) / 86400_000)) : null;

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const bySolver = new Map<string, any>();
  for (const t of teams) {
    const prev = bySolver.get(t.solver_id);
    const better = !prev || (type === "International"
      ? (t.name_en.toLowerCase() === t.country.toLowerCase() && prev.name_en.toLowerCase() !== prev.country.toLowerCase()) || (!!t.name_zh && !prev.name_zh)
      : !!t.league && !prev.league);
    if (better) bySolver.set(t.solver_id, t);
  }

  const rows: RankingRow[] = ratings.flatMap((r) => {
    const t = bySolver.get(r.solver_id);
    if (!t) return [];
    const lg = one<{ name_en: string; name_zh: string | null; display_order: number }>(t.league);
    const prev = prevBySolver.get(String(r.solver_id));
    return [{
      team_id: t.id, solver_id: r.solver_id, rank: r.rank, prev_rank: prev?.rank ?? null, name_en: t.name_en, name_zh: t.name_zh,
      transfermarkt_id: t.transfermarkt_id, league_en: lg?.name_en ?? null, league_zh: lg?.name_zh ?? null,
      league_order: lg?.display_order ?? 99, country: t.country, offence: r.offence, defence: r.defence,
      rating_linear: r.rating_linear, prev_rating_linear: prev?.rating_linear ?? null,
    }];
  });
  const mean = (k: "avg_goal" | "home_adv", d: number) => (lgs?.length ? lgs.reduce((s, x) => s + Number(x[k]), 0) / lgs.length : d);
  return { updated_at: run.as_of as string, compare_days: compareDays, avg_goal: mean("avg_goal", fallback.avg_goal), home_adv: mean("home_adv", fallback.home_adv), rho: Number(run.rho), rows };
}

export async function getRankings(): Promise<RankingsData> {
  const sb = getSupabase();
  if (!sb) return { Club: EMPTY_GROUP(0.3), International: EMPTY_GROUP(0.25) };
  const [Club, International] = await Promise.all([fetchRankingsByType(sb, "Club"), fetchRankingsByType(sb, "International")]);
  return { Club, International };
}

export async function getSimulations(): Promise<SimulationLeague[]> {
  const sb = getSupabase();
  if (!sb) return [];
  const { data: sims } = await sb.from("simulations")
    .select("league_id, rows, round_columns, position_count, updated_at, league:leagues!inner(id, name_en, name_zh, transfermarkt_id, season_status, display_order, sim_config, stage_tables)")
    .neq("league.season_status", "Completed");
  if (!sims?.length) return [];

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const ids = [...new Set(sims.flatMap((s) => ((s.rows ?? []) as any[]).map((r) => r.team_id as number)))];
  const { data: teams } = ids.length ? await sb.from("teams").select("id, name_en, name_zh, transfermarkt_id").in("id", ids) : { data: [] };
  const teamMap = new Map((teams ?? []).map((t) => [t.id, t]));

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return (sims as any[]).map((s) => {
    const lg = one<{
      name_en: string; name_zh: string | null; transfermarkt_id: string | null; display_order: number;
      sim_config?: { top_spots?: number; playoff_spots?: number; relegation_spots?: number; rel_playoff_spots?: number; group_stage?: string } | null;
      stage_tables?: Array<{ round?: string; groups?: Array<{ name?: string; teams?: number[] }> }> | null;
    }>(s.league)!;
    const stageGroupByTid = new Map<number, string>();
    const targetStage = lg.sim_config?.group_stage?.trim().toLowerCase();
    const stages = lg.stage_tables ?? [];
    const orderedStages = targetStage
      ? [...stages.filter((st) => st.round?.trim().toLowerCase() === targetStage), ...stages]
      : stages;
    for (const st of orderedStages) {
      const gs = (st.groups ?? []).filter((g) => g.name && (g.teams?.length ?? 0) > 0);
      if (gs.length > 1) {
        for (const g of gs) for (const tid of g.teams ?? []) stageGroupByTid.set(Number(tid), String(g.name));
        break;
      }
    }
    return {
      league_id: s.league_id, name_en: lg.name_en, name_zh: lg.name_zh, transfermarkt_id: lg.transfermarkt_id, display_order: lg.display_order,
      position_count: s.position_count ?? 0, round_columns: s.round_columns ?? [],
      top_spots: lg.sim_config?.top_spots ?? 4, playoff_spots: lg.sim_config?.playoff_spots ?? 0,
      relegation_spots: lg.sim_config?.relegation_spots ?? 3, rel_playoff_spots: lg.sim_config?.rel_playoff_spots ?? 0, updated_at: s.updated_at,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      rows: (s.rows ?? []).map((r: any) => {
        const t = teamMap.get(r.team_id);
        return {
          team_id: r.team_id, group: r.group ?? stageGroupByTid.get(Number(r.team_id)) ?? null,
          name_en: t?.name_en ?? `#${r.team_id}`, name_zh: t?.name_zh ?? null,
          transfermarkt_id: t?.transfermarkt_id ?? null, rating_linear: r.rating_linear ?? null,
          expected_points: r.projected_points ?? r.expected_points ?? 0, expected_gd: r.projected_gd ?? r.expected_gd ?? 0,
          positions: r.positions ?? {}, rounds: r.rounds ?? {},
        };
      }),
    };
  }).sort((a, b) => a.display_order - b.display_order || a.name_en.localeCompare(b.name_en));
}

async function getChampionValuePicks(sb: SupabaseClient): Promise<ChampionValuePick[]> {
  const { data: sims } = await sb
    .from("simulations")
    .select("league_id, rows, league:leagues!inner(id, name_en, name_zh, transfermarkt_id, season_status)")
    .neq("league.season_status", "Completed");
  if (!sims?.length) return [];

  const leagueById = new Map<number, { name_en: string; name_zh: string | null; transfermarkt_id: string | null }>();
  const probByLeagueTeam = new Map<string, number>();
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  for (const s of sims as any[]) {
    const lid = Number(s.league_id);
    const lg = one<{ name_en: string; name_zh: string | null; transfermarkt_id: string | null }>(s.league);
    if (!lg) continue;
    leagueById.set(lid, lg);
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    for (const r of (s.rows ?? []) as any[]) {
      probByLeagueTeam.set(`${lid}:${Number(r.team_id)}`, Number(r.rounds?.winner ?? r.positions?._1 ?? 0));
    }
  }
  const simLeagueIds = [...leagueById.keys()];
  if (!simLeagueIds.length) return [];

  const { data: latestRow } = await sb
    .from("hkjc_champion_odds")
    .select("snapshot_date")
    .in("league_id", simLeagueIds)
    .order("snapshot_date", { ascending: false })
    .limit(1)
    .maybeSingle();
  if (!latestRow?.snapshot_date) return [];

  const latestDate = String(latestRow.snapshot_date);
  const { data: rawChp } = await sb
    .from("hkjc_champion_odds")
    .select("snapshot_date, hkjc_pool_id, hkjc_selection_id, tournament_name_en, tournament_name_zh, league_id, pool_status, selection_name_en, selection_name_zh, team_id, selection_status, odds, team:teams(id, name_en, name_zh, transfermarkt_id)")
    .eq("snapshot_date", latestDate)
    .in("league_id", simLeagueIds)
    .not("team_id", "is", null)
    .gt("odds", 1);

  const poolInvSum = new Map<string, number>();
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  for (const r of (rawChp ?? []) as any[]) {
    if (r.selection_status === "ELIMINATED" || r.pool_status === "CLOSED") continue;
    const o = Number(r.odds);
    if (o > 1) {
      const pid = String(r.hkjc_pool_id);
      poolInvSum.set(pid, (poolInvSum.get(pid) ?? 0) + 1 / o);
    }
  }

  const out: ChampionValuePick[] = [];
  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  for (const r of (rawChp ?? []) as any[]) {
    if (r.selection_status === "ELIMINATED" || r.pool_status === "CLOSED") continue;
    const lid = Number(r.league_id);
    const tid = Number(r.team_id);
    const odds = Number(r.odds);
    const modelProb = probByLeagueTeam.get(`${lid}:${tid}`) ?? 0;
    const invTotal = poolInvSum.get(String(r.hkjc_pool_id)) ?? 0;
    const marketProb = invTotal >= 0.99 ? (1 / odds) / invTotal : null;
    const overround = invTotal >= 0.99 ? invTotal - 1 : null;
    const divergence = marketProb != null ? modelProb - marketProb : null;
    const val = kellyValue(modelProb, odds, marketProb);
    if (!val) continue;
    const { edge, kelly } = val;

    const lg = leagueById.get(lid);
    const tm = one<TeamRef>(r.team);
    out.push({
      kind: "champion",
      id: `chp-${String(r.hkjc_pool_id)}-${String(r.hkjc_selection_id)}`,
      market: "CHP",
      snapshot_date: latestDate,
      league_id: lid,
      league_name_en: lg?.name_en ?? String(r.tournament_name_en ?? r.hkjc_pool_id),
      league_name_zh: lg?.name_zh ?? (r.tournament_name_zh as string | null) ?? null,
      league_transfermarkt_id: lg?.transfermarkt_id ?? null,
      team: {
        id: tm?.id ?? tid,
        name_en: tm?.name_en ?? String(r.selection_name_en ?? tid),
        name_zh: tm?.name_zh ?? (r.selection_name_zh as string | null) ?? null,
        transfermarkt_id: tm?.transfermarkt_id ?? null,
      },
      model_prob: Math.round(modelProb * 10000) / 10000,
      market_prob: marketProb != null ? Math.round(marketProb * 10000) / 10000 : null,
      overround: overround != null ? Math.round(overround * 10000) / 10000 : null,
      divergence: divergence != null ? Math.round(divergence * 10000) / 10000 : null,
      is_divergence_alert: divergence != null && divergence > DIV_ALERT_THRESHOLD,
      hkjc_odds: odds,
      edge: Math.round(edge * 10000) / 10000,
      kelly_fraction: Math.round(kelly * 10000) / 10000,
    });
  }
  return out;
}

export async function getTeamDetail(teamId: number): Promise<TeamDetailData | null> {
  const sb = getSupabase();
  if (!sb || !Number.isFinite(teamId)) return null;
  const { data: t } = await sb.from("teams").select("id, solver_id, type, country, name_en, name_zh, transfermarkt_id, league:leagues(name_en, name_zh)").eq("id", teamId).maybeSingle();
  if (!t) return null;

  const [hist, { data: recent }, { data: upcoming }] = await Promise.all([
    // eslint-disable-next-line @typescript-eslint/no-explicit-any
    fetchAll<any>((a, b) => sb.from("team_ratings").select("offence, defence, rating_linear, rank, run:solver_runs!inner(as_of)").eq("solver_id", t.solver_id).eq("team_type", t.type).order("run_id", { ascending: true }).range(a, b)),
    sb.from("matches").select(MATCH_SELECT).eq("status", "complete").or(`home_team_id.eq.${teamId},away_team_id.eq.${teamId}`).order("kickoff_at", { ascending: false }).limit(10),
    sb.from("matches").select(MATCH_SELECT).eq("status", "incomplete").or(`home_team_id.eq.${teamId},away_team_id.eq.${teamId}`).gte("kickoff_at", new Date().toISOString()).order("kickoff_at").limit(5),
  ]);
  const lg = one<{ name_en: string; name_zh: string | null }>(t.league as unknown as { name_en: string; name_zh: string | null } | null);
  const byDay = new Map<string, { date: string; rating_linear: number; offence: number; defence: number; rank: number | null }>();
  for (const h of hist.sort((a, b) => (one<{ as_of: string }>(a.run)?.as_of ?? "").localeCompare(one<{ as_of: string }>(b.run)?.as_of ?? ""))) {
    const date = (one<{ as_of: string }>(h.run)?.as_of ?? "").slice(0, 10);
    if (date) byDay.set(date, { date, rating_linear: h.rating_linear, offence: h.offence, defence: h.defence, rank: h.rank });
  }
  return {
    team: { id: t.id, type: t.type, country: t.country, name_en: t.name_en, name_zh: t.name_zh, transfermarkt_id: t.transfermarkt_id, league_en: lg?.name_en ?? null, league_zh: lg?.name_zh ?? null },
    history: [...byDay.values()],
    recent: mapMatches(recent, true),
    upcoming: mapMatches(upcoming, false),
  };
}

export async function getCalibration(): Promise<CalibrationRow[]> {
  const sb = getSupabase();
  if (!sb) return [];
  const rows = ((await sb.from("calibration_metrics").select("*").in("scope", ["all", "hkjc_model", "hkjc_market"])).data ?? []) as CalibrationRow[];
  return rows.sort((a, b) => (PERIOD_ORDER.indexOf(a.period) + 1 || 99) - (PERIOD_ORDER.indexOf(b.period) + 1 || 99));
}

export async function getValuePicks(): Promise<ValuePickItem[]> {
  const sb = getSupabase();
  if (!sb) return [];
  const [{ data }, champPicks] = await Promise.all([
    sb.from("value_picks")
      .select(`match_id, market, selection, line, model_prob, market_prob, overround, divergence, is_divergence_alert, hkjc_odds, edge, kelly_fraction,
        match:matches!inner(kickoff_at, status, ${MATCH_CORE_SELECT})`)
      .eq("match.status", "incomplete").order("kelly_fraction", { ascending: false }).limit(100),
    getChampionValuePicks(sb),
  ]);

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const matchPicks: MatchValuePick[] = ((data ?? []) as any[]).flatMap((r) => {
    const m = one<any>(r.match), league = one<LeagueRef>(m?.league), home = one<TeamRef>(m?.home), away = one<TeamRef>(m?.away);
    if (!m || !league || !home || !away) return [];
    const preds = (m.match_predictions ?? []) as PredRef[];
    return [{
      kind: "match",
      id: `match-${r.match_id}-${r.market}-${r.selection}`,
      match_id: r.match_id, market: r.market, selection: r.selection, line: r.line,
      model_prob: r.model_prob,
      market_prob: r.market_prob ?? null,
      overround: r.overround ?? null,
      divergence: r.divergence ?? null,
      is_divergence_alert: Boolean(r.is_divergence_alert),
      hkjc_odds: r.hkjc_odds, edge: r.edge, kelly_fraction: r.kelly_fraction,
      kickoff_at: m.kickoff_at, league, home, away, pred: preds.find((p) => !p.is_prematch) ?? preds[0] ?? null,
    }];
  });

  return [...matchPicks, ...champPicks].sort((a, b) => b.kelly_fraction - a.kelly_fraction || b.edge - a.edge);
}

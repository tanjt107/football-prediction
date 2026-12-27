import { createClient, type SupabaseClient } from "@supabase/supabase-js";

export type TeamRef = { id: number; name_en: string; name_zh: string | null; transfermarkt_id: number | null };
export type LeagueRef = { id: number; name_en: string; name_zh: string | null; type: "Club" | "International"; display_order: number };
export type PredRef = { is_prematch: boolean; home_exp: number; away_exp: number; prob_home: number; prob_draw: number; prob_away: number };
export type OddsRef = { had_h: number | null; had_d: number | null; had_a: number | null; hdc_line: string | null; hdc_h: number | null; hdc_a: number | null };

export type MatchItem = {
  id: number;
  kickoff_at: string;
  is_neutral: boolean;
  home_goals: number | null;
  away_goals: number | null;
  league: LeagueRef;
  home: TeamRef;
  away: TeamRef;
  pred: PredRef | null;
  odds: OddsRef | null;
};

export type RankingRow = {
  team_id: number;
  solver_id: string;
  rank: number;
  name_en: string;
  name_zh: string | null;
  transfermarkt_id: number | null;
  league_en: string | null;
  league_zh: string | null;
  country: string;
  offence: number;
  defence: number;
  rating_linear: number;
};

export type RankingsData = Record<"Club" | "International", { updated_at: string | null; rows: RankingRow[] }>;

export type SimulationRow = {
  team_id: number;
  name_en: string;
  name_zh: string | null;
  transfermarkt_id: number | null;
  expected_points: number;
  expected_gd: number;
  positions: Record<string, number>;
  rounds: Record<string, number>;
};

export type SimulationLeague = {
  league_id: number;
  name_en: string;
  name_zh: string | null;
  display_order: number;
  position_count: number;
  round_columns: string[];
  updated_at: string;
  rows: SimulationRow[];
};

const one = <T,>(v: T | T[] | null | undefined): T | null => (Array.isArray(v) ? (v[0] ?? null) : (v ?? null));

export function getSupabase(): SupabaseClient | null {
  const url = process.env.NEXT_PUBLIC_SUPABASE_URL;
  const key = process.env.NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY || process.env.NEXT_PUBLIC_SUPABASE_ANON_KEY;
  return url && key ? createClient(url, key, { auth: { persistSession: false } }) : null;
}

const MATCH_SELECT = `
  id, kickoff_at, is_neutral, home_goals, away_goals,
  league:leagues(id, name_en, name_zh, type, display_order),
  home:teams!matches_home_team_id_fkey(id, name_en, name_zh, transfermarkt_id),
  away:teams!matches_away_team_id_fkey(id, name_en, name_zh, transfermarkt_id),
  match_predictions(is_prematch, home_exp, away_exp, prob_home, prob_draw, prob_away),
  hkjc_odds(had_h, had_d, had_a, hdc_line, hdc_h, hdc_a)
`;

async function queryMatches(opts: { status: string; from: string; to: string; asc: boolean; prematch: boolean }): Promise<MatchItem[]> {
  const sb = getSupabase();
  if (!sb) return [];
  const { data } = await sb
    .from("matches")
    .select(MATCH_SELECT)
    .eq("status", opts.status)
    .gte("kickoff_at", opts.from)
    .lte("kickoff_at", opts.to)
    .order("kickoff_at", { ascending: opts.asc })
    .limit(400);

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return ((data ?? []) as any[]).flatMap((r) => {
    const league = one<LeagueRef>(r.league);
    const home = one<TeamRef>(r.home);
    const away = one<TeamRef>(r.away);
    if (!league || !home || !away) return [];
    const preds = (r.match_predictions ?? []) as PredRef[];
    const pred = preds.find((p) => p.is_prematch === opts.prematch) ?? preds[0] ?? null;
    return [{
      id: r.id,
      kickoff_at: r.kickoff_at,
      is_neutral: r.is_neutral,
      home_goals: r.home_goals,
      away_goals: r.away_goals,
      league,
      home,
      away,
      pred,
      odds: (r.hkjc_odds?.[0] as OddsRef | undefined) ?? null,
    }];
  });
}

export function getUpcomingMatches() {
  const now = Date.now();
  return queryMatches({
    status: "incomplete",
    from: new Date(now - 3 * 3600_000).toISOString(),
    to: new Date(now + 14 * 86400_000).toISOString(),
    asc: true,
    prematch: false,
  });
}

export function getResults(from: string, to: string) {
  return queryMatches({ status: "complete", from, to, asc: false, prematch: true });
}

async function fetchRankingsByType(sb: SupabaseClient, type: "Club" | "International") {
  const { data: run } = await sb
    .from("solver_runs").select("id, as_of").eq("team_type", type).order("as_of", { ascending: false }).limit(1).maybeSingle();
  if (!run) return { updated_at: null, rows: [] as RankingRow[] };

  const [{ data: ratings }, { data: teams }] = await Promise.all([
    sb.from("team_ratings").select("solver_id, offence, defence, rating_linear, rank")
      .eq("run_id", run.id).eq("team_type", type).not("rank", "is", null).order("rank").limit(1500),
    sb.from("teams").select("id, solver_id, name_en, name_zh, country, transfermarkt_id, league:leagues(name_en, name_zh)")
      .eq("type", type).eq("in_team_rating", true).limit(2500),
  ]);

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const bySolver = new Map<string, any>();
  for (const t of teams ?? []) if (!bySolver.has(t.solver_id) || t.league) bySolver.set(t.solver_id, t);

  const rows: RankingRow[] = (ratings ?? []).flatMap((r) => {
    const t = bySolver.get(r.solver_id);
    if (!t) return [];
    const lg = one<{ name_en: string; name_zh: string | null }>(t.league);
    return [{
      team_id: t.id, solver_id: r.solver_id, rank: r.rank, name_en: t.name_en, name_zh: t.name_zh,
      transfermarkt_id: t.transfermarkt_id, league_en: lg?.name_en ?? null, league_zh: lg?.name_zh ?? null,
      country: t.country, offence: r.offence, defence: r.defence, rating_linear: r.rating_linear,
    }];
  });
  return { updated_at: run.as_of as string, rows };
}

export async function getRankings(): Promise<RankingsData> {
  const sb = getSupabase();
  if (!sb) return { Club: { updated_at: null, rows: [] }, International: { updated_at: null, rows: [] } };
  const [Club, International] = await Promise.all([fetchRankingsByType(sb, "Club"), fetchRankingsByType(sb, "International")]);
  return { Club, International };
}

export async function getSimulations(): Promise<SimulationLeague[]> {
  const sb = getSupabase();
  if (!sb) return [];
  const { data: sims } = await sb
    .from("simulations")
    .select("league_id, rows, round_columns, position_count, updated_at, league:leagues!inner(id, name_en, name_zh, season_status, display_order)")
    .neq("league.season_status", "Completed");
  if (!sims?.length) return [];

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  const ids = [...new Set(sims.flatMap((s) => ((s.rows ?? []) as any[]).map((r) => r.team_id as number)))];
  const { data: teams } = ids.length ? await sb.from("teams").select("id, name_en, name_zh, transfermarkt_id").in("id", ids) : { data: [] };
  const teamMap = new Map((teams ?? []).map((t) => [t.id, t]));

  // eslint-disable-next-line @typescript-eslint/no-explicit-any
  return (sims as any[]).map((s) => {
    const lg = one<{ name_en: string; name_zh: string | null; display_order: number }>(s.league)!;
    return {
      league_id: s.league_id,
      name_en: lg.name_en,
      name_zh: lg.name_zh,
      display_order: lg.display_order,
      position_count: s.position_count ?? 0,
      round_columns: s.round_columns ?? [],
      updated_at: s.updated_at,
      // eslint-disable-next-line @typescript-eslint/no-explicit-any
      rows: (s.rows ?? []).map((r: any) => {
        const t = teamMap.get(r.team_id);
        return {
          team_id: r.team_id, name_en: t?.name_en ?? `#${r.team_id}`, name_zh: t?.name_zh ?? null,
          transfermarkt_id: t?.transfermarkt_id ?? null, expected_points: r.expected_points ?? 0,
          expected_gd: r.expected_gd ?? 0, positions: r.positions ?? {}, rounds: r.rounds ?? {},
        };
      }),
    };
  }).sort((a, b) => a.display_order - b.display_order || a.name_en.localeCompare(b.name_en));
}

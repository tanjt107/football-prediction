export interface SimulationSummary {
  league_key: string;
  name: string;
  name_en: string;
  transfermarkt_id?: string | null;
  category: string;
  updated_at?: string | null;
}

export interface MetaResponse {
  data_source: string;
  last_updated?: string | null;
  simulations: SimulationSummary[];
}

interface MatchBase {
  match_id: string;
  league_name: string;
  league_name_en: string;
  league_transfermarkt_id?: string | null;
  home_name: string;
  home_name_en: string;
  home_transfermarkt_id?: number | null;
  away_name: string;
  away_name_en: string;
  away_transfermarkt_id?: number | null;
  prob_home?: number | null;
  prob_draw?: number | null;
  prob_away?: number | null;
}

export interface ScheduleMatch extends MatchBase {
  kick_off_time: string;
  home_rating?: number | null;
  away_rating?: number | null;
  home_exp?: number | null;
  away_exp?: number | null;
  hkjc_home?: number | null;
  hkjc_draw?: number | null;
  hkjc_away?: number | null;
  is_neutral: boolean;
  update_at?: string | null;
}

export interface ResultMatch extends MatchBase {
  match_date: string;
  home_goals: number;
  away_goals: number;
  home_adj?: number | null;
  away_adj?: number | null;
  home_xg?: number | null;
  away_xg?: number | null;
}

export interface TeamRatingRow {
  rank: number;
  rank_7d_diff?: number | null;
  solver_id: string;
  team_type: string;
  name: string;
  name_en: string;
  transfermarkt_id?: number | null;
  league_name?: string | null;
  league_name_en?: string | null;
  league_transfermarkt_id?: string | null;
  offence: number;
  defence: number;
  rating: number;
  updated_at?: string | null;
}

export interface SimulationRow {
  team_id?: number | null;
  name: string;
  name_en: string;
  transfermarkt_id?: number | null;
  group?: string | null;
  rating?: number | null;
  offence?: number | null;
  defence?: number | null;
  projected_points?: number | null;
  projected_gd?: number | null;
  positions: Record<string, number>;
  rounds: Record<string, number>;
}

export interface SimulationDetailResponse {
  meta: SimulationSummary;
  rows: SimulationRow[];
  round_columns: string[];
  position_count: number;
}

create table public.model_config (
  id bigint generated always as identity primary key,
  team_type text not null check (team_type in ('Club', 'International')),
  params jsonb not null,
  val_log_loss double precision,
  val_rps double precision,
  val_brier double precision,
  is_active boolean not null default false,
  created_at timestamptz not null default now()
);
create unique index model_config_active_idx on public.model_config (team_type) where is_active;

create table public.leagues (
  id bigint primary key,
  footystats_name text not null unique,
  country text not null,
  type text not null check (type in ('Club', 'International')),
  division text not null,
  format text not null default 'Domestic League',
  is_league boolean not null default true,
  hkjc_id text,
  transfermarkt_id text,
  name_en text not null,
  name_zh text,
  display_order integer not null default 50,
  latest_season_id bigint,
  season_year text,
  season_status text not null default 'In Progress',
  is_simulate boolean not null default false,
  sim_config jsonb,
  ai_verified_at timestamptz
);
create index leagues_hkjc_idx on public.leagues (hkjc_id) where hkjc_id is not null;

create table public.teams (
  id bigint primary key,
  solver_id text not null,
  type text not null check (type in ('Club', 'International')),
  country text not null,
  league_id bigint references public.leagues (id) on delete set null,
  hkjc_id text,
  transfermarkt_id integer,
  name_en text not null,
  name_zh text,
  in_team_rating boolean not null default true,
  ai_verified_at timestamptz
);
create index teams_solver_idx on public.teams (solver_id, type);
create index teams_league_idx on public.teams (league_id);
create index teams_hkjc_idx on public.teams (hkjc_id) where hkjc_id is not null;

create table public.matches (
  id bigint primary key,
  season_id bigint not null,
  season_year text,
  league_id bigint not null references public.leagues (id) on delete cascade,
  kickoff_at timestamptz not null,
  status text not null,
  home_team_id bigint not null references public.teams (id) on delete cascade,
  away_team_id bigint not null references public.teams (id) on delete cascade,
  is_neutral boolean not null default false,
  home_goals integer,
  away_goals integer,
  home_goal_timings jsonb,
  away_goal_timings jsonb,
  home_xg double precision,
  away_xg double precision
);
create index matches_status_kickoff_idx on public.matches (status, kickoff_at desc);
create index matches_league_kickoff_idx on public.matches (league_id, kickoff_at desc);
create index matches_home_idx on public.matches (home_team_id, kickoff_at desc);
create index matches_away_idx on public.matches (away_team_id, kickoff_at desc);

create table public.hkjc_odds (
  hkjc_match_id text primary key,
  match_id bigint references public.matches (id) on delete set null,
  league_id bigint references public.leagues (id) on delete set null,
  home_team_id bigint references public.teams (id) on delete set null,
  away_team_id bigint references public.teams (id) on delete set null,
  kickoff_at timestamptz not null,
  hkjc_tournament_id text,
  tournament_name_en text,
  tournament_name_zh text,
  hkjc_home_id text,
  home_name_en text,
  home_name_zh text,
  hkjc_away_id text,
  away_name_en text,
  away_name_zh text,
  is_neutral boolean not null default false,
  had_h double precision,
  had_d double precision,
  had_a double precision,
  hdc_line text,
  hdc_h double precision,
  hdc_a double precision,
  updated_at timestamptz not null default now()
);
create index hkjc_odds_kickoff_idx on public.hkjc_odds (kickoff_at);
create index hkjc_odds_match_idx on public.hkjc_odds (match_id) where match_id is not null;

create table public.solver_runs (
  id bigint generated always as identity primary key,
  team_type text not null check (team_type in ('Club', 'International')),
  config_id bigint references public.model_config (id) on delete set null,
  as_of timestamptz not null,
  rho double precision not null,
  converged boolean not null default true,
  created_at timestamptz not null default now()
);
create index solver_runs_latest_idx on public.solver_runs (team_type, as_of desc);

create table public.league_ratings (
  run_id bigint not null references public.solver_runs (id) on delete cascade,
  division text not null,
  avg_goal double precision not null,
  home_adv double precision not null,
  primary key (run_id, division)
);

create table public.team_ratings (
  run_id bigint not null references public.solver_runs (id) on delete cascade,
  solver_id text not null,
  team_type text not null check (team_type in ('Club', 'International')),
  offence double precision not null,
  defence double precision not null,
  rating double precision not null,
  rating_linear double precision not null,
  rank integer,
  primary key (run_id, solver_id, team_type)
);
create index team_ratings_rank_idx on public.team_ratings (run_id, team_type, rank);
create index team_ratings_history_idx on public.team_ratings (solver_id, team_type, run_id desc);

create table public.match_predictions (
  match_id bigint not null references public.matches (id) on delete cascade,
  is_prematch boolean not null default false,
  run_id bigint references public.solver_runs (id) on delete set null,
  home_exp double precision not null,
  away_exp double precision not null,
  prob_home double precision not null,
  prob_draw double precision not null,
  prob_away double precision not null,
  updated_at timestamptz not null default now(),
  primary key (match_id, is_prematch)
);

create table public.value_picks (
  match_id bigint not null references public.matches (id) on delete cascade,
  market text not null check (market in ('HAD', 'HDC')),
  selection text not null,
  line text,
  model_prob double precision not null,
  hkjc_odds double precision not null,
  edge double precision not null,
  kelly_fraction double precision not null,
  updated_at timestamptz not null default now(),
  primary key (match_id, market, selection)
);

create table public.simulations (
  league_id bigint primary key references public.leagues (id) on delete cascade,
  rows jsonb not null,
  round_columns jsonb not null default '[]'::jsonb,
  position_count integer not null default 0,
  updated_at timestamptz not null default now()
);

create table public.calibration_metrics (
  period text not null,
  scope text not null,
  matches_count integer not null,
  log_loss double precision not null,
  rps double precision not null,
  brier_score double precision not null,
  accuracy double precision not null,
  bins jsonb not null,
  updated_at timestamptz not null default now(),
  primary key (period, scope)
);

grant select on all tables in schema public to anon, authenticated;

do $$
declare
  tbl text;
begin
  foreach tbl in array array[
    'model_config', 'leagues', 'teams', 'matches', 'hkjc_odds',
    'solver_runs', 'league_ratings', 'team_ratings', 'match_predictions',
    'value_picks', 'simulations', 'calibration_metrics'
  ] loop
    execute format('alter table public.%I enable row level security;', tbl);
    execute format(
      'create policy "public_read" on public.%I for select to anon, authenticated using (true);',
      tbl
    );
  end loop;
end $$;

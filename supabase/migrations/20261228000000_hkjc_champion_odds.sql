create table if not exists public.hkjc_champion_odds (
  snapshot_date date not null,
  hkjc_pool_id text not null,
  hkjc_selection_id text not null,
  hkjc_tournament_id text not null,
  hkjc_tournament_code text,
  tournament_name_en text,
  tournament_name_zh text,
  league_id bigint references public.leagues (id) on delete set null,
  pool_name_en text,
  pool_name_zh text,
  pool_status text,
  selection_name_en text,
  selection_name_zh text,
  team_id bigint references public.teams (id) on delete set null,
  selection_status text,
  odds double precision,
  updated_at timestamptz not null default now(),
  primary key (snapshot_date, hkjc_pool_id, hkjc_selection_id)
);

create index if not exists hkjc_champion_odds_tourn_date_idx
  on public.hkjc_champion_odds (hkjc_tournament_id, snapshot_date desc);

create index if not exists hkjc_champion_odds_league_date_idx
  on public.hkjc_champion_odds (league_id, snapshot_date desc)
  where league_id is not null;

grant select on public.hkjc_champion_odds to anon, authenticated;

alter table public.hkjc_champion_odds enable row level security;

do $$
begin
  if not exists (
    select 1 from pg_policies
    where schemaname = 'public' and tablename = 'hkjc_champion_odds' and policyname = 'public_read'
  ) then
    create policy "public_read" on public.hkjc_champion_odds
      for select to anon, authenticated using (true);
  end if;
end $$;

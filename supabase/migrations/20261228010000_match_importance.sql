create table if not exists public.match_importance (
  match_id bigint primary key references public.matches (id) on delete cascade,
  max_drama double precision not null,
  home_drama double precision not null,
  away_drama double precision not null,
  home_swing double precision not null,
  away_swing double precision not null,
  home_target text,
  away_target text,
  home_probs jsonb,
  away_probs jsonb,
  updated_at timestamptz not null default now()
);

create index if not exists match_importance_drama_idx
  on public.match_importance (max_drama desc);

grant select on public.match_importance to anon, authenticated;

alter table public.match_importance enable row level security;

do $$
begin
  if not exists (
    select 1 from pg_policies
    where schemaname = 'public' and tablename = 'match_importance' and policyname = 'public_read'
  ) then
    create policy "public_read" on public.match_importance
      for select to anon, authenticated using (true);
  end if;
end $$;

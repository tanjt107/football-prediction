alter table public.matches add column if not exists round_id integer;
alter table public.leagues add column if not exists stage_tables jsonb;

-- Remove unused odds and value picks tables, plus market benchmark rows/columns.

drop table if exists public.value_picks;
drop table if exists public.hkjc_odds;
drop table if exists public.hkjc_champion_odds;

delete from public.calibration_metrics where scope <> 'all';

alter table public.calibration_metrics
  drop column if exists meta;

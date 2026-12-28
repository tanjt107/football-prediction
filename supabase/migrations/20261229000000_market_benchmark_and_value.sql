-- Preserve pre-match opening & closing HKJC odds, enrich value_picks with market context,
-- and attach optional benchmark metadata to calibration_metrics.

alter table public.hkjc_odds
  add column if not exists open_had_h double precision,
  add column if not exists open_had_d double precision,
  add column if not exists open_had_a double precision,
  add column if not exists open_hdc_line text,
  add column if not exists open_hdc_h double precision,
  add column if not exists open_hdc_a double precision,
  add column if not exists is_prematch_close boolean not null default true;

alter table public.value_picks
  add column if not exists market_prob double precision,
  add column if not exists overround double precision,
  add column if not exists divergence double precision,
  add column if not exists is_divergence_alert boolean not null default false;

alter table public.calibration_metrics
  add column if not exists meta jsonb;

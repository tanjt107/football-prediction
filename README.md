# Football Analysis (v3)

Automated football ratings, match probability forecasts, tournament Monte Carlo simulations, and HKJC value analysis — powered by **Supabase (Postgres)**, **Next.js on Vercel**, **GitHub Actions**, and **Vercel AI Gateway**.

## Architecture

- **Database (`supabase/migrations/`)**: Single Postgres schema with public read-only RLS (`anon`/`authenticated` `SELECT` only).
- **Pipeline (`pipeline/`)**: Lean Python 3.12 package:
  - **Ingestion**: FootyStats (paginated 5-year auto-backfill + smart 3-day delta sync) & HKJC GraphQL live HAD/HDC odds.
  - **AI Ops**: Autonomous entity matching (FootyStats ↔ HKJC ↔ Transfermarkt via Wikidata + LLM) and tournament `sim_config` inference with synthetic dry-run guardrails via Vercel AI Gateway.
  - **Math Model**: Auto-calibrated xG & late-goal adjustment, hierarchical Dixon-Coles multiplicative Poisson MLE with exponential time decay, competition-tier weighting, BFS isolated-league detection, vectorized 10,000-run tournament simulator, calibration metrics (Log-loss / RPS / Brier), and monthly walk-forward tuning with `0.0005` improvement guardrail.
- **Automation (`.github/workflows/`)**:
  - `pipeline.yml`: Every 2 hours delta sync + weekly Monday 03:00 UTC active-season refresh + manual `workflow_dispatch`.
  - `tune.yml`: Monthly walk-forward hyperparameter tuning.
- **Web App (`web/`)**: Next.js App Router + TypeScript + Tailwind v4 with ISR caching, EN / 繁體中文 toggle, Dark / Light mode, and an optional Hong Kong (`hkg1`) `/api/hkjc-proxy` route:
  - `/` Matches · `/results` Results · `/rankings` Rankings · `/simulations` Simulations · `/teams/[id]` Team Detail · `/matchup` Matchup Simulator · `/calibration` Model Calibration · `/value` Value Picks.

## Quick Start

### 1. Supabase Schema
Create a Supabase project and run [`supabase/migrations/20261227000000_init_schema.sql`](supabase/migrations/20261227000000_init_schema.sql) in the SQL Editor (or via `supabase db push`).

### 2. Python Pipeline
```bash
cp .env.example .env  # fill DATABASE_URL, FOOTYSTATS_API_KEY, AI_GATEWAY_API_KEY
pip install -e ./pipeline
football run-all      # full backfill + AI ops + solve + simulate + calibrate
pytest -v pipeline/tests
```

### 3. Next.js Web App
```bash
cd web
npm install
# set NEXT_PUBLIC_SUPABASE_URL and NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY in web/.env.local
npm run dev
```

### 4. Deployment (Zero-Cost Stack)
- **Vercel**: Import this repo with **Root Directory = `web`** and set `NEXT_PUBLIC_SUPABASE_URL` & `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`.
- **GitHub Actions**:
  - **Secrets**: `DATABASE_URL`, `FOOTYSTATS_API_KEY`, `AI_GATEWAY_API_KEY`
  - **Variables (optional)**: `LLM_MODEL` (default `google/gemini-2.5-flash`), `HKJC_PROXY_URL` (set to `https://<your-vercel-app>/api/hkjc-proxy` if HKJC blocks GitHub Actions US IPs).

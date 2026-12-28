# Football Analysis (v3)

**Live:** [Football Analysis](https://football-prediction-chi.vercel.app/)

Automated football ratings, match probability forecasts, league & cup Monte Carlo simulations, and HKJC value analysis — powered by **Supabase (Postgres)**, **Next.js on Vercel**, and **GitHub Actions** ($0/month, zero external AI dependencies).

## Architecture

- **Database (`supabase/migrations/`)**: Clean Postgres schema with public read-only RLS (`anon`/`authenticated` `SELECT` only).
- **Pipeline (`pipeline/`)**: Lean Python 3.12 package:
  - **Ingestion**: FootyStats (paginated 5-year auto-backfill + smart 3-day delta sync + cup stage tables), HKJC GraphQL live HAD/HDC & champion (CHP) odds + `teamList` + peak-date historical schedule matcher, and Wikidata `P7223`/`P7441` crest & HK Traditional Chinese enricher.
  - **Math Model**: Auto-calibrated xG targets, hierarchical Dixon-Coles multiplicative Poisson MLE with exponential time decay, competition-tier weighting, post-L2 `rating_scale` debiasing, BFS isolated-league detection, vectorized 10,000-run league & Swiss/group/knockout cup simulator, calibration metrics (Log-loss / RPS / Brier), and monthly walk-forward tuning with `0.0005` guardrail.
- **Automation (`.github/workflows/`)**:
  - `pipeline.yml`: Hourly (`:17`) delta sync + weekly Monday `03:37` UTC active-season refresh + manual `workflow_dispatch`.
  - `tune.yml`: Monthly walk-forward hyperparameter tuning.
- **Web App (`web/`)**: Next.js App Router + TypeScript + Tailwind v4 with ISR caching, EN / 繁體中文 toggle, Dark / Light mode, and an optional Hong Kong (`hkg1`) `/api/hkjc-proxy` route.

## Quick Start

### 1. Supabase Schema
Run the SQL files in [`supabase/migrations/`](supabase/migrations/) in the Supabase SQL Editor.

### 2. Python Pipeline
```bash
cp .env.example .env  # fill DATABASE_URL, FOOTYSTATS_API_KEY
pip install -e ./pipeline
football run-all
pytest -v pipeline/tests
```

### 3. Deployment
- **Vercel**: Import this repo with **Root Directory = `web`** and set `NEXT_PUBLIC_SUPABASE_URL` & `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`.
- **GitHub Actions**:
  - **Secrets**: `DATABASE_URL`, `FOOTYSTATS_API_KEY`
  - **Variables (optional)**: `HKJC_PROXY_URL` (`https://football-prediction-chi.vercel.app/api/hkjc-proxy`)

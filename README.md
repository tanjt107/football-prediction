# Football Analysis

End-to-end football team rating, match prediction, and tournament Monte Carlo simulation platform on GCP, with a public web dashboard.

**Live Dashboard:** [Football Analysis](https://football-web-5acc4unsvq-df.a.run.app/)

## Features

- **Matches (`賽事預測`)**: Upcoming match predictions with team ratings, expected goals, 1X2 probabilities, neutral-venue handling, and HKJC odds.
- **Results (`賽果回顧`)**: Completed match reviews with customizable start/end dates (default: last 7 days), actual score, adjusted goals, xG, and realized-outcome probability highlights.
- **Rankings (`球隊評分`)**: Club and International power rankings with 7-day rank movement, attack/defense ratings, league filters, and update timestamps.
- **Simulations (`聯賽模擬`)**: 10,000 Monte Carlo season and knockout simulations for active competitions, with clickable column sorting (default: champion/winner probability descending).
- **UI**: Bilingual (**English / 繁體中文**) and **Dark / Light** mode.

## Methodology

- **Goal Adjustment**: Late goals scored by a leading team after the 70th minute decay linearly down to 0.5 at 90'+, then blend with FootyStats expected goals (`xG`) when available to reduce match randomness.
- **Team & League Rating Model (`src/shared/model/solver.py`)**: L2-regularized multiplicative Poisson MLE (`scipy.optimize` L-BFGS-B) with Dixon-Coles low-score correlation ($\rho$ for 0-0, 1-0, 0-1, 1-1):
  - Expected goals: $\lambda_H = \exp(\mu + h \cdot \mathbb{1}_{\text{home}} + \alpha_H + \delta_A)$, $\lambda_A = \exp(\mu - h \cdot \mathbb{1}_{\text{home}} + \alpha_A + \delta_H)$
  - Time-weighted match recency (1-year window for domestic club matches, 5-year window for continental/international matches, plus a recent-form bonus).
  - Scoreline probabilities are evaluated up to 12 goals per team (mirrored in BigQuery JS UDF `functions.matchProbs`).
- **Team Rating (0–100)**: Expected percentage of possible points against an average neutral team (3 for win, 1 for draw, 0 for loss).
- **Tournament Simulation (`src/function/simulate_tournament/`)**: 10,000 Monte Carlo iterations per active competition using Dixon-Coles scoreline sampling, league/group tiebreakers, and extra-time/penalty knockout rules.

## Architecture

- **Data Pipeline (Cloud Functions Gen 2 + Cloud Scheduler + Pub/Sub + GCS + BigQuery)**:
  - Ingests FootyStats match/xG/season data and HKJC odds/results into GCS external tables.
  - Maintains `master` teams/leagues, runs the rating solver and tournament simulations, and exposes views in BigQuery.
- **Public API (`src/api/`)**: Read-only FastAPI service querying BigQuery (`solver.*`, `simulation.*`, `footystats.*`, `hkjc.*`, `master.*`) with a 20-minute TTL cache and `MOCK_DATA` mode for local development.
- **Web App (`src/web/`)**: React + Vite + TypeScript + Tailwind CSS v4 served via Nginx on Cloud Run, reverse-proxying `/api/*` to the FastAPI Cloud Run service.
- **Infrastructure (`infrastructure/`)**: Single-root Terraform managing GCP Cloud Functions (with content-hashed zips dynamically bundling `src/shared/`), BigQuery, GCS, Artifact Registry, and Cloud Run.

## Repository Layout

```text
assets/          Manual team/league mappings & tournament simulation configs
src/
  shared/        Shared GCP helpers & statistical model (solver.py, probs.py)
  function/      Cloud Functions (FootyStats, HKJC, solver, tournament simulator)
  bigquery/      External table schemas, SQL views, TVFs, JS UDF (matchProbs.js)
  api/           Read-only FastAPI backend + standalone SQL queries
  web/           React + TypeScript frontend + Nginx production container
infrastructure/  Terraform root & reusable modules (cloud-run, event-function, bigquery, ...)
tests/           Pytest suite (model, simulation, BigQuery UDF parity, API)
```

## Local Development

### 1. Run Unit Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -v tests
```

### 2. Run API + Web Locally

**Terminal 1 — FastAPI (Mock Data)**:
```powershell
$env:MOCK_DATA = "true"
$env:PYTHONPATH = "src/api"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
*(To query live BigQuery instead, remove `MOCK_DATA`, set `$env:GCP_PROJECT = "football-prediction-prod"`, and run `gcloud auth application-default login`.)*

**Terminal 2 — React**:
```powershell
npm --prefix src/web install
npm --prefix src/web run dev
```

Open `http://localhost:5173`.

## Deployment

```powershell
# 1. Sync GCP data pipeline & Artifact Registry
gcloud auth application-default login
terraform -chdir=infrastructure init
terraform -chdir=infrastructure apply

# 2. Build & push API and Web images to Artifact Registry
gcloud auth login
$REGISTRY = terraform -chdir=infrastructure output -raw web_artifact_registry
gcloud builds submit --project football-prediction-prod --tag "$REGISTRY/football-api:latest" src/api
gcloud builds submit --project football-prediction-prod --tag "$REGISTRY/football-web:latest" src/web

# 3. Deploy Cloud Run services (football-api + football-web)
terraform -chdir=infrastructure apply -var="deploy_web_services=true"
terraform -chdir=infrastructure output web_url
```

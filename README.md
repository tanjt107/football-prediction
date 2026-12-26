# Football Prediction Analytics (Dixon-Coles v2)

End-to-end football rating, match prediction, and tournament Monte Carlo simulation platform on GCP, with a FastAPI + React web dashboard.

## Architecture

- **Data Pipeline (GCP Cloud Functions + GCS + BigQuery)**: Ingests FootyStats match/xG data and HKJC odds/results, maintains `master` teams/leagues, and exposes analytics views in BigQuery (`outputs.*`).
- **Statistical Model (`src/shared/model/`)**: L2-regularized **Dixon-Coles multiplicative Poisson MLE** (`scipy.optimize` L-BFGS-B):
  - Expected goals: $\lambda_H = \exp(\mu + h \cdot \mathbb{1}_{\text{home}} + \alpha_H + \delta_A)$, $\lambda_A = \exp(\mu + \alpha_A + \delta_H)$
  - Time-decayed match weights (exponential half-life) and neutral-venue support (`no_home_away`).
  - Dixon-Coles low-score correlation parameter $\rho$ for 0-0, 1-0, 0-1, 1-1 scorelines.
  - Scoreline grid evaluated up to 12 goals per team (mirrored in BigQuery JS UDF `functions.matchProbs`).
  - Goal adjustment blends late-goal-adjusted goals with FootyStats xG.
- **Tournament Simulation (`src/function/simulate_tournament/`)**: 10,000 Monte Carlo runs per competition using exact Dixon-Coles scoreline sampling and tiebreakers.
- **Public Analytics API (`src/api/`)**: Read-only FastAPI service querying BigQuery (`outputs.*`, `solver.*`, `simulation.*`) with a 20-minute TTL cache and `MOCK_DATA` mode for local development.
- **Web Dashboard (`src/web/`)**: React + Vite + TypeScript + Tailwind CSS v4 (English / 繁體中文, Dark / Light mode) covering Schedule, Results, Rankings, and Simulations.
- **Infrastructure (`infrastructure/`)**: Single-environment Terraform root managing GCP Cloud Functions (with `src/shared/` bundled dynamically), BigQuery, GCS, and Cloud Run (`football-api`, `football-web`).

## Repository Layout

```text
src/
  shared/        Shared GCP helpers & Dixon-Coles model (solver.py, probs.py)
  function/      Cloud Functions (FootyStats, HKJC, solver, tournament simulator)
  bigquery/      External table schemas, SQL views, TVFs, JS UDF (matchProbs.js)
  api/           Read-only FastAPI backend + standalone SQL queries
  web/           React + TypeScript frontend + Nginx production container
infrastructure/  Terraform root & reusable modules (cloud-run, event-function, bigquery, ...)
tests/           Pytest suite (model, simulation, BigQuery UDF parity, API)
```

## Local Development

### 1. Run Unit Tests

```bash
python -m pytest -v tests
```

### 2. Run API + Web Dashboard Locally (Mock Data)

Terminal 1 (FastAPI):
```powershell
$env:MOCK_DATA = "true"
$env:PYTHONPATH = "src/api"
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
*(To query live BigQuery instead, omit `MOCK_DATA`, set `GCP_PROJECT=football-prediction-prod`, and run `gcloud auth application-default login`.)*

Terminal 2 (React):
```powershell
npm --prefix src/web install
npm --prefix src/web run dev
```

Open `http://localhost:5173`.

## Cloud Run Deployment

1. **Create Artifact Registry (`web-apps`) & sync data pipeline**:
   ```bash
   cd infrastructure
   terraform init
   terraform plan
   terraform apply
   ```
2. **Build & push API and Web container images** (from repo root):
   ```powershell
   $REGISTRY = terraform -chdir=infrastructure output -raw web_artifact_registry
   gcloud builds submit --project football-prediction-prod --tag "$REGISTRY/football-api:latest" src/api
   gcloud builds submit --project football-prediction-prod --tag "$REGISTRY/football-web:latest" src/web
   ```
3. **Deploy Cloud Run services**:
   ```bash
   cd infrastructure
   terraform apply -var="deploy_web_services=true"
   ```
   `football-web` (Nginx) automatically reverse-proxies `/api/*` to `football-api`'s Cloud Run URL.

from __future__ import annotations

import os
from pathlib import Path
import sys

os.environ["MOCK_DATA"] = "true"

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src" / "api"))

from fastapi.testclient import TestClient  # noqa: E402
from app.main import app  # noqa: E402

client = TestClient(app)


def test_health_and_meta():
    assert client.get("/api/health").json()["status"] == "ok"
    meta = client.get("/api/meta").json()
    assert meta["data_source"] == "mock"
    assert len(meta["simulations"]) >= 2


def test_schedule_and_results():
    sch = client.get("/api/schedule").json()
    assert len(sch) > 0 and "prob_home" in sch[0]

    filtered = client.get("/api/schedule", params={"search": "Arsenal"}).json()
    assert len(filtered) > 0
    assert all("Arsenal" in m["home_name_en"] or "Arsenal" in m["away_name_en"] for m in filtered)

    assert len(client.get("/api/results").json()) > 0
    assert len(client.get("/api/results", params={"start_date": "2020-01-01", "end_date": "2099-12-31"}).json()) > 0


def test_ratings():
    clubs = client.get("/api/ratings", params={"type": "Club"}).json()
    assert len(clubs) > 5 and clubs[0]["rank"] == 1
    assert len(client.get("/api/ratings", params={"type": "International"}).json()) > 3


def test_simulations():
    sims = client.get("/api/simulations").json()
    assert len(sims) > 0
    detail = client.get(f"/api/simulations/{sims[0]['league_key']}")
    assert detail.status_code == 200 and len(detail.json()["rows"]) > 0
    assert client.get("/api/simulations/unknown-league").status_code == 404

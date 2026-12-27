from __future__ import annotations

from datetime import datetime, timezone

from football.ai.ops import SimConfigSpec, validate_sim_config_dry_run
from football.ingest.footystats import normalize_match, select_seasons_to_sync
from football.ingest.hkjc import match_hkjc_by_schedule, parse_hkjc_match


def test_parse_hkjc_match_had_hdc_and_neutral():
    raw = {
        "id": "5001",
        "kickOffTime": "2026-12-27T20:00:00+08:00",
        "homeTeam": {"id": "H1", "name_en": "Arsenal", "name_ch": "阿仙奴"},
        "awayTeam": {"id": "A1", "name_en": "Liverpool", "name_ch": "利物浦"},
        "tournament": {"id": "T1", "name_en": "Premier League", "name_ch": "英超"},
        "venue": {"code": "N"},
        "foPools": [
            {
                "oddsType": "HAD",
                "lines": [
                    {"combinations": [{"str": "H", "currentOdds": "2.10"}, {"str": "D", "currentOdds": "3.40"}, {"str": "A", "currentOdds": "3.10"}]}
                ],
            },
            {
                "oddsType": "HDC",
                "lines": [
                    {"main": True, "condition": "-0.5/-1.0", "combinations": [{"str": "H", "currentOdds": "1.95"}, {"str": "A", "currentOdds": "1.88"}]}
                ],
            },
        ],
    }
    parsed = parse_hkjc_match(raw)
    assert parsed["hkjc_match_id"] == "5001"
    assert parsed["is_neutral"] is True
    assert parsed["had_h"] == 2.10 and parsed["had_d"] == 3.40 and parsed["had_a"] == 3.10
    assert parsed["hdc_line"] == "-0.5/-1.0" and parsed["hdc_h"] == 1.95


def test_normalize_footystats_match():
    row = normalize_match(
        {
            "id": 99,
            "roundID": 125877,
            "date_unix": 1798372800,
            "status": "complete",
            "homeID": 101,
            "awayID": 102,
            "no_home_away": 1,
            "homeGoalCount": 2,
            "awayGoalCount": 1,
            "goal_timings_recorded": 1,
            "homeGoals": ["12", "85"],
            "awayGoals": ["44"],
            "team_a_xg": 1.85,
            "team_b_xg": 0.92,
        },
        league_id=10,
        season_id=500,
        season_year="2026/2027",
    )
    assert row[0] == 99 and row[4] == 125877 and row[9] is True and row[10] == 2 and row[11] == 1
    assert row[12] == ["12", "85"] and row[14] == 1.85


def test_sim_config_dry_run_guardrail():
    assert validate_sim_config_dry_run(SimConfigSpec(kind="league", top_spots=4, relegation_spots=3))
    assert validate_sim_config_dry_run(SimConfigSpec(kind="split", split_size=2))
    assert validate_sim_config_dry_run(SimConfigSpec(kind="knockout", round_names=["semi_finals", "final"], two_legs_rounds=["semi_finals"]))


def test_select_seasons_to_sync():
    seasons = [
        {"id": 1, "year": "2019/2020"},
        {"id": 2, "year": "2023/2024"},
        {"id": 3, "year": "2025/2026"},
        {"id": 4, "year": "2026/2027"},
    ]
    latest, delta = select_seasons_to_sync(seasons, known_seasons={2, 4}, stale_seasons={4}, min_year=2021, is_active_latest=True, full_sync=False)
    assert latest == 4 and [s["id"] for s in delta] == [3, 4]

    _, quiet = select_seasons_to_sync(seasons, known_seasons={2, 3, 4}, stale_seasons=set(), min_year=2021, is_active_latest=True, full_sync=False)
    assert quiet == []

    _, weekly = select_seasons_to_sync(seasons, known_seasons={2, 3, 4}, stale_seasons=set(), min_year=2021, is_active_latest=True, full_sync=True)
    assert [s["id"] for s in weekly] == [4]

    _, done = select_seasons_to_sync(seasons, known_seasons={2, 3, 4}, stale_seasons=set(), min_year=2021, is_active_latest=False, full_sync=True)
    assert done == []


def test_match_hkjc_by_schedule():
    ko = datetime(2026, 12, 27, 15, 0, tzinfo=timezone.utc)
    cands = [{"id": 77, "league_id": 10, "home_team_id": 1, "away_team_id": 2, "kickoff_at": ko, "home_en": "Arsenal FC", "away_en": "Liverpool FC"}]
    hit = match_hkjc_by_schedule({"kickoff_at": ko, "home_name_en": "Arsenal", "away_name_en": "Liverpool"}, cands, None, None)
    assert hit is not None and hit["id"] == 77

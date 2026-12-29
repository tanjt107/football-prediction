from __future__ import annotations

from datetime import datetime, timezone

from football.ingest.footystats import is_neutral_competition, normalize_match, select_seasons_to_sync
from football.ingest import hkjc as hkjc_mod
from football.ingest.hkjc import is_women_match, match_hkjc_by_schedule, parse_hkjc_match
from football.ingest.wikidata import _clean_zh, enrich_from_wikidata


def test_parse_hkjc_match_for_mapping():
    raw = {
        "id": "5001",
        "kickOffTime": "2026-12-27T20:00:00+08:00",
        "homeTeam": {"id": "H1", "name_en": "Arsenal", "name_ch": "阿仙奴"},
        "awayTeam": {"id": "A1", "name_en": "Liverpool", "name_ch": "利物浦"},
        "tournament": {"id": "T1", "code": "EPL", "name_en": "Premier League", "name_ch": "英超"},
    }
    parsed = parse_hkjc_match(raw)
    assert parsed["hkjc_match_id"] == "5001"
    assert parsed["hkjc_tournament_id"] == "EPL"
    assert parsed["hkjc_home_id"] == "H1" and parsed["home_name_zh"] == "阿仙奴"
    assert parsed["hkjc_away_id"] == "A1" and parsed["away_name_zh"] == "利物浦"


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
    # FootyStats no_home_away=1 must NOT flip is_neutral unless the competition itself is neutral
    assert row[0] == 99 and row[4] == 125877 and row[9] is False and row[10] == 2 and row[11] == 1
    assert row[12] == ["12", "85"] and row[14] == 1.85

    row_neutral = normalize_match(
        {"id": 100, "date_unix": 1798372800, "status": "incomplete", "homeID": 1, "awayID": 2},
        league_id=10,
        season_id=500,
        season_year="2026",
        is_neutral_league=True,
    )
    assert row_neutral[9] is True
    assert is_neutral_competition("International World Cup") is True
    assert is_neutral_competition("International FIFA World Cup 2026") is True
    assert is_neutral_competition("International WC Qualification Europe") is False
    assert is_neutral_competition("Europe UEFA Champions League") is False
    assert is_neutral_competition("Argentina Primera División") is False
    assert is_neutral_competition("England Community Shield") is True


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


def test_women_and_youth_matches_are_rejected():
    assert is_women_match("A-League Women", "女子澳洲職業聯賽") is True
    assert is_women_match("Brisbane Roar Women", "布里斯班獅吼女足") is True
    assert is_women_match("British Virgin Islands", "英屬處女群島") is False
    assert is_women_match("A-League Men", "澳洲職業聯賽") is False

    ko_men = datetime(2026, 12, 30, 8, 40, tzinfo=timezone.utc)
    ko_women = datetime(2026, 12, 30, 5, 50, tzinfo=timezone.utc)
    cands = [{"id": 8597497, "league_id": 17326, "home_team_id": 604, "away_team_id": 600, "kickoff_at": ko_men, "home_en": "Brisbane Roar", "away_en": "Perth Glory FC"}]
    assert match_hkjc_by_schedule(
        {
            "kickoff_at": ko_women,
            "tournament_name_en": "A-League Women",
            "tournament_name_zh": "女子澳洲職業聯賽",
            "home_name_en": "Brisbane Roar Women",
            "home_name_zh": "布里斯班獅吼女足",
            "away_name_en": "Perth Glory Women",
            "away_name_zh": "珀斯光輝女足",
        },
        cands,
        None,
        None,
    ) is None
    assert match_hkjc_by_schedule(
        {"kickoff_at": ko_men, "home_name_en": "Brisbane Roar U21", "away_name_en": "Perth Glory U21"},
        cands,
        None,
        None,
    ) is None


def test_clean_zh_strips_suffix():
    assert _clean_zh("理文足球會") == "理文"
    assert _clean_zh("香港足球代表隊") == "香港"
    assert _clean_zh("南通支云足球俱乐部") in ("南通支雲", "南通支云")


def test_fetch_hkjc_matches_sends_whitelisted_variables(monkeypatch):
    captured: dict[str, object] = {}

    def fake_post_gql(proxy_url: str, payload: dict, client=None) -> dict:
        captured["payload"] = payload
        return {"matches": []}

    monkeypatch.setattr(hkjc_mod, "_post_gql", fake_post_gql)
    assert hkjc_mod.fetch_hkjc_matches() == []
    payload = captured["payload"]
    assert "$fbOddsTypes: [FBOddsType]!" in payload["query"]
    assert payload["variables"]["fbOddsTypes"] == ["HAD"]
    assert payload["variables"]["fbOddsTypesM"] == ["HAD"]
    assert payload["variables"]["showAllMatch"] is True


def test_enrich_from_wikidata_does_not_query_dropped_hkjc_odds():
    queries: list[str] = []

    class FakeDB:
        def fetch_all(self, sql: str, params=()):
            queries.append(sql)
            return []

        def execute(self, sql: str, params=()):
            queries.append(sql)

        def executemany(self, sql: str, params_seq):
            queries.append(sql)
            return 0

    assert enrich_from_wikidata(FakeDB(), limit=10) == (0, 0)
    assert queries and all("hkjc_odds" not in q.lower() for q in queries)

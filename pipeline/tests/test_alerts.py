from __future__ import annotations

import json
from typing import Any

import httpx

from football.alerts import ALERT_LABEL, extract_pool_id, format_champion_alert_issue, sync_champion_alerts


class _FakeDB:
    def __init__(self, rows: list[dict[str, Any]]):
        self._rows = rows

    def fetch_all(self, _sql: str, _params: Any = None) -> list[dict[str, Any]]:
        return list(self._rows)


def _pool(pool_id: str, name_en: str, *, has_sim: bool = False, league_id: int | None = 17111, code: str = "ELC") -> dict[str, Any]:
    return {
        "hkjc_pool_id": pool_id,
        "hkjc_tournament_id": "50072185",
        "hkjc_tournament_code": code,
        "tournament_name_en": name_en,
        "tournament_name_zh": "英格蘭聯賽盃" if code == "ELC" else None,
        "snapshot_date": "2026-12-28",
        "league_id": league_id,
        "footystats_name": "England League Cup" if league_id else None,
        "is_simulate": has_sim,
        "season_status": "In Progress" if league_id else None,
        "has_sim": has_sim,
        "active_selections": 4,
    }


def test_format_and_extract_pool_id():
    title, body = format_champion_alert_issue(_pool("2193205018", "English League Cup"))
    assert "英格蘭聯賽盃 / English League Cup (ELC)" in title
    assert "league_id = 17111" in body
    assert extract_pool_id(body) == "2193205018"

    title_unmapped, body_unmapped = format_champion_alert_issue(_pool("999", "Unknown Cup", league_id=None, code="UNK"))
    assert "Unknown Cup (UNK)" in title_unmapped
    assert "league_id IS NULL" in body_unmapped
    assert extract_pool_id(body_unmapped) == "999"


def test_sync_champion_alerts_opens_dedups_and_autoclose():
    existing_issues = [
        # Already open & still unsimulated -> keep open, do not duplicate
        {"number": 10, "state": "open", "body": "<!-- hkjc-chp-pool:1001 -->"},
        # Manually closed by user -> do not re-open even though still unsimulated
        {"number": 11, "state": "closed", "body": "<!-- hkjc-chp-pool:1002 -->"},
        # Open but now simulated -> auto-close
        {"number": 12, "state": "open", "body": "<!-- hkjc-chp-pool:1003 -->"},
        # Open but no longer in active HKJC champion pools -> auto-close
        {"number": 13, "state": "open", "body": "<!-- hkjc-chp-pool:9999 -->"},
    ]
    opened_payloads: list[dict[str, Any]] = []
    comments: list[tuple[str, str]] = []
    closed_urls: list[str] = []

    def handler(req: httpx.Request) -> httpx.Response:
        if req.method == "GET" and req.url.path.endswith("/issues"):
            return httpx.Response(200, json=existing_issues)
        if req.method == "POST" and req.url.path.endswith("/issues"):
            payload = json.loads(req.content)
            opened_payloads.append(payload)
            return httpx.Response(201, json={"number": 20, **payload})
        if req.method == "POST" and req.url.path.endswith("/comments"):
            comments.append((req.url.path, json.loads(req.content)["body"]))
            return httpx.Response(201, json={"id": 1})
        if req.method == "PATCH":
            closed_urls.append(req.url.path)
            return httpx.Response(200, json={"state": "closed"})
        raise AssertionError(f"Unexpected request: {req.method} {req.url}")

    db = _FakeDB([
        _pool("1001", "Still Open Cup", has_sim=False),
        _pool("1002", "Dismissed Cup", has_sim=False),
        _pool("1003", "Now Simulated League", has_sim=True),
        _pool("2193205018", "English League Cup", has_sim=False),
    ])

    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        res = sync_champion_alerts(db, github_token="tok", github_repository="owner/repo", client=client)

    assert res == {"unsimulated": 3, "opened": 1, "closed": 2}
    assert len(opened_payloads) == 1
    assert opened_payloads[0]["labels"] == [ALERT_LABEL]
    assert extract_pool_id(opened_payloads[0]["body"]) == "2193205018"
    assert sorted(closed_urls) == ["/repos/owner/repo/issues/12", "/repos/owner/repo/issues/13"]
    comment_map = dict(comments)
    assert "已完成模擬" in comment_map["/repos/owner/repo/issues/12/comments"]
    assert "唔再喺最新開售名單內" in comment_map["/repos/owner/repo/issues/13/comments"]


def test_sync_champion_alerts_skips_without_credentials():
    db = _FakeDB([_pool("2193205018", "English League Cup", has_sim=False)])
    res = sync_champion_alerts(db, github_token="", github_repository="")
    assert res == {"unsimulated": 1, "opened": 0, "closed": 0}

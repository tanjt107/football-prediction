from __future__ import annotations

import logging
import re
from typing import Any

import httpx

from football.db import Database

ALERT_LABEL = "hkjc-champion-alert"
_GITHUB_API = "https://api.github.com"
_POOL_MARKER_RE = re.compile(r"<!--\s*hkjc-chp-pool:([^\s>]+)\s*-->")

_ACTIVE_POOLS_SQL = """
with latest as (
  select max(snapshot_date) as d from public.hkjc_champion_odds
)
select
  c.hkjc_pool_id,
  max(c.hkjc_tournament_id) as hkjc_tournament_id,
  max(c.hkjc_tournament_code) as hkjc_tournament_code,
  max(c.tournament_name_en) as tournament_name_en,
  max(c.tournament_name_zh) as tournament_name_zh,
  max(c.snapshot_date) as snapshot_date,
  max(c.league_id) as league_id,
  max(l.footystats_name) as footystats_name,
  bool_or(coalesce(l.is_simulate, false)) as is_simulate,
  max(l.season_status) as season_status,
  bool_or(s.league_id is not null) as has_sim,
  count(*) filter (where coalesce(c.selection_status, '') != 'ELIMINATED') as active_selections
from public.hkjc_champion_odds c
join latest on c.snapshot_date = latest.d
left join public.leagues l on l.id = c.league_id
left join public.simulations s on s.league_id = c.league_id
where coalesce(c.pool_status, '') != 'CLOSED'
group by c.hkjc_pool_id
order by max(c.tournament_name_en) asc
"""


def load_active_champion_pools(db: Database) -> list[dict[str, Any]]:
    return db.fetch_all(_ACTIVE_POOLS_SQL)


def extract_pool_id(body: str | None) -> str | None:
    if not body:
        return None
    m = _POOL_MARKER_RE.search(body)
    return m.group(1) if m else None


def format_champion_alert_issue(pool: dict[str, Any]) -> tuple[str, str]:
    pool_id = str(pool["hkjc_pool_id"])
    name_en = str(pool.get("tournament_name_en") or pool.get("hkjc_tournament_code") or pool_id)
    name_zh = pool.get("tournament_name_zh")
    code = pool.get("hkjc_tournament_code")
    tourn_id = pool.get("hkjc_tournament_id")
    snap_date = pool.get("snapshot_date")
    active_sel = pool.get("active_selections")
    league_id = pool.get("league_id")
    fs_name = pool.get("footystats_name")
    is_sim = bool(pool.get("is_simulate"))
    season_status = pool.get("season_status")

    label = f"{name_zh} / {name_en}" if name_zh else name_en
    code_suffix = f" ({code})" if code else ""
    title = f"[HKJC 冠軍盤未模擬] {label}{code_suffix}"

    lines = [
        "偵測到馬會現正開售冠軍盤，但系統目前尚未有對應模擬結果：",
        "",
        f"- **賽事名稱**：{label}",
        f"- **HKJC Code / Tournament ID**：`{code or 'N/A'}` / `{tourn_id or 'N/A'}`",
        f"- **HKJC Pool ID**：`{pool_id}`",
        f"- **最新快照日期**：`{snap_date}`（活躍球隊：{active_sel}）",
    ]
    if league_id is not None:
        lines.extend([
            f"- **已配對聯賽**：`league_id = {league_id}`（`{fs_name or 'N/A'}`，`is_simulate = {is_sim}`，`season_status = {season_status or 'N/A'}`）",
            "",
            "### 下一步",
            f"- 如需納入模擬，請於 `public.leagues` 將 `id = {league_id}` 設為 `is_simulate = true`（若屬盃賽，請確認 `CUP_SIM_DEFAULTS` / `sim_config` 賽制設定）。",
        ])
    else:
        lines.extend([
            "- **配對狀態**：尚未配對到 `public.leagues`（`league_id IS NULL`）",
            "",
            "### 下一步",
            f"- 如需納入模擬，請將對應 `public.leagues` 紀錄嘅 `hkjc_id` 設為 `{code or tourn_id}` 並開啟 `is_simulate = true`。",
        ])

    lines.extend([
        "- 如今季唔打算模擬此賽事，直接關閉此 Issue 即可（同一個 `hkjc_pool_id` 唔會重複開啟）。",
        "",
        f"<!-- hkjc-chp-pool:{pool_id} -->",
    ])
    return title, "\n".join(lines)


def _github_headers(token: str) -> dict[str, str]:
    return {
        "Authorization": f"Bearer {token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }


def _list_alert_issues(client: httpx.Client, repo: str) -> list[dict[str, Any]]:
    issues: list[dict[str, Any]] = []
    for page in range(1, 11):
        resp = client.get(
            f"{_GITHUB_API}/repos/{repo}/issues",
            params={"labels": ALERT_LABEL, "state": "all", "per_page": 100, "page": page},
        )
        resp.raise_for_status()
        raw = resp.json()
        issues.extend(it for it in raw if "pull_request" not in it)
        if len(raw) < 100:
            break
    return issues


def sync_champion_alerts(
    db: Database,
    github_token: str = "",
    github_repository: str = "",
    client: httpx.Client | None = None,
) -> dict[str, int]:
    pools = load_active_champion_pools(db)
    if not pools:
        logging.info("Champion alerts: no active HKJC champion pools found")
        return {"unsimulated": 0, "opened": 0, "closed": 0}

    unsimulated = [p for p in pools if not p.get("has_sim")]
    unsimulated_ids = {str(p["hkjc_pool_id"]) for p in unsimulated}
    simulated_ids = {str(p["hkjc_pool_id"]) for p in pools if p.get("has_sim")}

    token, repo = github_token.strip(), github_repository.strip()
    if not token or not repo:
        if unsimulated:
            names = ", ".join(str(p.get("tournament_name_en") or p["hkjc_pool_id"]) for p in unsimulated)
            logging.warning("Unsimulated HKJC champion pools (%d): %s (GitHub credentials not set, skipping issue sync)", len(unsimulated), names)
        return {"unsimulated": len(unsimulated), "opened": 0, "closed": 0}

    own_client = client is None
    http = client or httpx.Client(headers=_github_headers(token), timeout=20.0)
    opened = 0
    closed = 0
    try:
        existing = _list_alert_issues(http, repo)
        seen_pool_ids: set[str] = set()
        open_by_pool: dict[str, list[int]] = {}
        for issue in existing:
            pid = extract_pool_id(issue.get("body"))
            if not pid:
                continue
            seen_pool_ids.add(pid)
            if issue.get("state") == "open":
                open_by_pool.setdefault(pid, []).append(int(issue["number"]))

        for pool in unsimulated:
            pid = str(pool["hkjc_pool_id"])
            if pid in seen_pool_ids:
                continue
            title, body = format_champion_alert_issue(pool)
            resp = http.post(
                f"{_GITHUB_API}/repos/{repo}/issues",
                json={"title": title, "body": body, "labels": [ALERT_LABEL]},
            )
            resp.raise_for_status()
            opened += 1
            logging.info("Opened GitHub alert issue for unsimulated HKJC pool %s (%s)", pid, title)

        for pid, numbers in open_by_pool.items():
            if pid in unsimulated_ids:
                continue
            reason = (
                "此馬會冠軍盤已完成模擬，自動關閉提醒。"
                if pid in simulated_ids
                else "此馬會冠軍盤已唔再喺最新開售名單內，自動關閉提醒。"
            )
            for num in numbers:
                http.post(
                    f"{_GITHUB_API}/repos/{repo}/issues/{num}/comments",
                    json={"body": reason},
                ).raise_for_status()
                http.patch(
                    f"{_GITHUB_API}/repos/{repo}/issues/{num}",
                    json={"state": "closed"},
                ).raise_for_status()
                closed += 1
                logging.info("Auto-closed GitHub alert issue #%d for HKJC pool %s", num, pid)
    finally:
        if own_client:
            http.close()

    logging.info("Champion alerts synced: unsimulated=%d opened=%d closed=%d", len(unsimulated), opened, closed)
    return {"unsimulated": len(unsimulated), "opened": opened, "closed": closed}

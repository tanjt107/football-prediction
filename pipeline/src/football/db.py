from __future__ import annotations

from typing import Any, Sequence

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb


def _adapt(v: Any) -> Any:
    return Jsonb(v) if isinstance(v, (dict, list)) else v


class Database:
    def __init__(self, url: str) -> None:
        if not url:
            raise ValueError("DATABASE_URL is required")
        self.conn = psycopg.connect(url, row_factory=dict_row, autocommit=True)

    def __enter__(self) -> Database:
        return self

    def __exit__(self, *_: Any) -> None:
        self.conn.close()

    def fetch_all(self, sql: str, params: Sequence[Any] | None = None) -> list[dict[str, Any]]:
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            return list(cur.fetchall())

    def fetch_one(self, sql: str, params: Sequence[Any] | None = None) -> dict[str, Any] | None:
        with self.conn.cursor() as cur:
            cur.execute(sql, params)
            return cur.fetchone()

    def execute(self, sql: str, params: Sequence[Any] | None = None) -> None:
        with self.conn.cursor() as cur:
            cur.execute(sql, params)

    def executemany(self, sql: str, rows: Sequence[Sequence[Any]]) -> int:
        if not rows:
            return 0
        with self.conn.cursor() as cur:
            cur.executemany(sql, [tuple(_adapt(v) for v in r) for r in rows])
        return len(rows)

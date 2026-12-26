from __future__ import annotations

from functools import lru_cache
from typing import Any

from google.cloud import bigquery

from gcp.util import safe_load_json

SQL_TYPES = {str: "STRING", int: "INT64", float: "FLOAT64", bool: "BOOL"}


@lru_cache(maxsize=1)
def get_client() -> bigquery.Client:
    return bigquery.Client()


def query_dict(query: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
    job_config = (
        bigquery.QueryJobConfig(
            query_parameters=[
                bigquery.ScalarQueryParameter(key, SQL_TYPES[type(value)], value)
                for key, value in params.items()
            ]
        )
        if params
        else None
    )
    query_job = get_client().query(query, job_config=job_config)
    return [safe_load_json(dict(row)) for row in query_job.result()]

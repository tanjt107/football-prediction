from __future__ import annotations

import time
from typing import Any

import httpx

_RETRY_STATUS = (429, 500, 502, 503, 504)


def request_json(
    method: str,
    url: str,
    *,
    client: httpx.Client | None = None,
    params: dict[str, Any] | None = None,
    json: dict[str, Any] | None = None,
    headers: dict[str, str] | None = None,
    attempts: int = 3,
    backoff_shift: int = 0,
    timeout: float = 30.0,
) -> Any:
    for attempt in range(attempts):
        try:
            if client is not None:
                res = client.request(method, url, params=params, json=json, headers=headers, timeout=timeout)
            else:
                res = httpx.request(method, url, params=params, json=json, headers=headers, timeout=timeout)
            if res.status_code in _RETRY_STATUS and attempt < attempts - 1:
                time.sleep(2 ** (attempt + backoff_shift))
                continue
            res.raise_for_status()
            return res.json()
        except httpx.TransportError:
            if attempt == attempts - 1:
                raise
            time.sleep(2 ** (attempt + backoff_shift))
    return {}

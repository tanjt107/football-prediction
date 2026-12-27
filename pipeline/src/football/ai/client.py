from __future__ import annotations

import json
import time
from typing import TypeVar

import httpx
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)


class LLMClient:
    def __init__(self, api_key: str, base_url: str, model: str) -> None:
        self.api_key = api_key
        self.base_url = base_url.rstrip("/")
        self.model = model

    def complete_json(self, system_prompt: str, user_prompt: str, schema: type[T]) -> T:
        if not self.api_key:
            raise ValueError("AI_GATEWAY_API_KEY is required")

        schema_hint = json.dumps(schema.model_json_schema(), ensure_ascii=False)
        payload = {
            "model": self.model,
            "temperature": 0.0,
            "response_format": {"type": "json_object"},
            "messages": [
                {"role": "system", "content": f"{system_prompt}\nReturn ONLY valid JSON matching schema:\n{schema_hint}"},
                {"role": "user", "content": user_prompt},
            ],
        }
        headers = {"Authorization": f"Bearer {self.api_key}", "Content-Type": "application/json"}
        for attempt in range(2):
            res = httpx.post(f"{self.base_url}/chat/completions", headers=headers, json=payload, timeout=60.0)
            if res.status_code == 429 and attempt == 0:
                wait = min(int(res.headers.get("retry-after") or 45), 60)
                time.sleep(wait)
                continue
            if not res.is_success:
                raise RuntimeError(f"AI Gateway {res.status_code}: {res.text[:300]}")
            return schema.model_validate_json(res.json()["choices"][0]["message"]["content"])
        raise RuntimeError("AI Gateway request failed after retry")

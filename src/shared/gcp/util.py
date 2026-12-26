from __future__ import annotations

import base64
import json
from typing import Any


def safe_load_json(s: Any) -> Any:
    if not isinstance(s, (str, bytes, bytearray)):
        return s
    try:
        return json.loads(s)
    except (json.decoder.JSONDecodeError, TypeError):
        return s


def decode_message(cloud_event: Any) -> dict[str, Any] | str:
    data = base64.b64decode(cloud_event.data["message"]["data"]).decode("utf-8")
    return safe_load_json(data)

from __future__ import annotations

from functools import lru_cache
import json
import os
from typing import Any

from google.cloud import pubsub_v1


@lru_cache(maxsize=1)
def get_client() -> pubsub_v1.PublisherClient:
    return pubsub_v1.PublisherClient()


def get_topic_path(topic: str) -> str:
    return get_client().topic_path(project=os.environ["GCP_PROJECT"], topic=topic)


def publish_json_message(topic: str, data: dict[str, Any]):
    return get_client().publish(topic, data=json.dumps(data).encode())

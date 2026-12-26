from __future__ import annotations

from functools import lru_cache
import json
import logging
import ssl
from typing import Any

import requests
import urllib3
from google.cloud import storage


@lru_cache(maxsize=1)
def get_client() -> storage.Client:
    return storage.Client()


class GCSUploadError(Exception):
    pass


def convert_to_newline_delimited_json(data: dict[str, Any] | list[Any]) -> str:
    if isinstance(data, list):
        return "\n".join(json.dumps(d) for d in data)
    return json.dumps(data)


def download_blob(blob_name: str, bucket_name: str) -> str:
    return get_client().bucket(bucket_name).blob(blob_name).download_as_text()


def upload_json_to_bucket(
    data: list[dict[str, Any]] | dict[str, Any],
    blob_name: str,
    bucket_name: str,
    hive_partitioning: dict[str, Any] | None = None,
) -> None:
    target_blob = get_directory(blob_name, hive_partitioning)
    blob = get_client().bucket(bucket_name).blob(target_blob)
    payload = convert_to_newline_delimited_json(data)

    try:
        blob.upload_from_string(payload)
        logging.info("Uploaded blob: blob_name=%s", target_blob)
    except (
        urllib3.exceptions.MaxRetryError,
        requests.exceptions.ReadTimeout,
        requests.exceptions.SSLError,
        ssl.SSLEOFError,
    ) as error:
        logging.warning("Upload failed: blob_name=%s error=%s", target_blob, error)
        raise GCSUploadError() from error


def get_directory(
    blob_name: str, hive_partitioning: dict[str, Any] | None = None
) -> str:
    if hive_partitioning:
        hive_dir = "/".join(
            f"{k}={str(v).replace('/', ' ')}" for k, v in hive_partitioning.items()
        )
        return "/".join([hive_dir, blob_name])
    return blob_name

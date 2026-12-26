from __future__ import annotations

import logging
import os


def setup_logging() -> None:
    if os.environ.get("LOCAL_DEV") == "1":
        logging.basicConfig(level=logging.INFO)
        return
    try:
        import google.cloud.logging

        google.cloud.logging.Client().setup_logging()
    except Exception:
        logging.basicConfig(level=logging.INFO)

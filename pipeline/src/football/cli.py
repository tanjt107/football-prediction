from __future__ import annotations

import argparse
import logging
import sys

from football.ai.client import LLMClient
from football.ai.ops import ensure_simulation_configs, resolve_unmatched_entities
from football.config import get_settings
from football.db import Database
from football.ingest.footystats import ingest_footystats
from football.ingest.hkjc import ingest_hkjc, sync_hkjc_history
from football.runner import run_backfill_calibration, run_calibrate, run_simulate, run_solve, run_tune

COMMANDS = ("ingest", "match", "solve", "simulate", "calibrate", "tune", "sync-hkjc-history", "backfill-calibration", "run-all")


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    parser = argparse.ArgumentParser(prog="football")
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("--type", choices=("Club", "International", "all"), default="all")
    parser.add_argument("--full", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    s = get_settings()
    if args.dry_run:
        logging.info("Dry-run OK: command=%s type=%s full=%s model=%s", args.command, args.type, args.full, s.llm_model)
        return 0

    types = ("Club", "International") if args.type == "all" else (args.type,)
    with Database(s.database_url) as db:
        if args.command in ("ingest", "run-all"):
            ingest_footystats(db, s.footystats_api_key, full_sync=args.full)
            try:
                ingest_hkjc(db, s.hkjc_proxy_url)
            except Exception as exc:
                logging.warning("HKJC ingest skipped: %s", exc)
        if args.command in ("match", "run-all") and s.ai_gateway_api_key:
            llm = LLMClient(s.ai_gateway_api_key, s.llm_base_url, s.llm_model)
            resolve_unmatched_entities(db, llm)
            ensure_simulation_configs(db, llm)
        if args.command in ("solve", "run-all"):
            for t in types:
                run_solve(db, t)
        if args.command in ("simulate", "run-all"):
            run_simulate(db, s.num_simulations)
        if args.command in ("calibrate", "run-all"):
            run_calibrate(db)
        if args.command == "tune":
            for t in types:
                run_tune(db, t)
        if args.command == "sync-hkjc-history":
            sync_hkjc_history(db, s.hkjc_proxy_url)
        if args.command == "backfill-calibration":
            run_backfill_calibration(db)
    return 0


if __name__ == "__main__":
    sys.exit(main())

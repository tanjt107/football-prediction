from __future__ import annotations

import argparse
import logging
import sys

from football.alerts import sync_champion_alerts
from football.config import get_settings
from football.db import Database
from football.ingest.footystats import ingest_footystats
from football.ingest.hkjc import ingest_hkjc, sync_hkjc_history
from football.ingest.wikidata import enrich_from_wikidata
from football.runner import run_backfill_calibration, run_calibrate, run_simulate, run_solve, run_tune

COMMANDS = ("ingest", "enrich", "solve", "simulate", "calibrate", "tune", "sync-hkjc-history", "backfill-calibration", "check-alerts", "run-all")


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
        logging.info("Dry-run OK: command=%s type=%s full=%s", args.command, args.type, args.full)
        return 0

    types = ("Club", "International") if args.type == "all" else (args.type,)
    with Database(s.database_url) as db:
        if args.command in ("ingest", "run-all"):
            ingest_footystats(db, s.footystats_api_key, full_sync=args.full)
            try:
                ingest_hkjc(db, s.hkjc_proxy_url)
            except Exception as exc:
                logging.warning("HKJC ingest skipped: %s", exc)
        if args.command in ("enrich", "run-all"):
            enrich_from_wikidata(db, limit=150 if args.command == "enrich" else 50)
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
            run_backfill_calibration(db, overwrite=args.full)
        if args.command in ("check-alerts", "run-all"):
            try:
                sync_champion_alerts(db, s.github_token, s.github_repository)
            except Exception as exc:
                if args.command == "check-alerts":
                    raise
                logging.warning("Champion alert sync skipped: %s", exc)
    return 0


if __name__ == "__main__":
    sys.exit(main())

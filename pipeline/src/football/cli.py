from __future__ import annotations

import argparse
import logging
import sys

COMMANDS = ("ingest", "match", "solve", "simulate", "calibrate", "tune", "run-all")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="football", description="Football Analysis v3 pipeline")
    parser.add_argument("command", choices=COMMANDS)
    parser.add_argument("--type", choices=("Club", "International", "all"), default="all")
    parser.add_argument("--dry-run", action="store_true")
    return parser


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    args = build_parser().parse_args(argv)
    logging.info("Command '%s' (type=%s, dry_run=%s) ready for implementation in next phases.", args.command, args.type, args.dry_run)
    return 0


if __name__ == "__main__":
    sys.exit(main())

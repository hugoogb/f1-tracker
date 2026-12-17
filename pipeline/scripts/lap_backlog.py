"""Report which races still need lap data, as JSON on stdout.

Runs on the box against PostgreSQL, no network. The weekly ingest workflow
calls it after `--openf1` to report what is still outstanding: a session OpenF1
has not published yet, retried next week.

    {"generated_at": ..., "count": 2, "targets": [
      {"race_id": "2025-17", "year": 2025, "round": 17,
       "date": "2025-09-07", "need": ["laps", "quali_sectors"]}]}

Everything except the JSON goes to stderr, so callers can redirect stdout
straight into a file.

Usage:
    uv run python scripts/lap_backlog.py [--need laps,quali_sectors]
                                          [--year-range 2018-2020 | --current-year]
                                          [--limit N] [--oldest-first]
"""

import argparse
import json
import sys
from datetime import UTC, datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent))

from src.cli import parse_year_range  # noqa: E402
from src.db.database import SessionLocal  # noqa: E402
from src.ingestion.lap_targets import KINDS, find_targets  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Races still missing lap data")
    parser.add_argument(
        "--need",
        default=",".join(KINDS),
        help=f"Comma-separated data kinds to look for (default: {','.join(KINDS)})",
    )
    parser.add_argument("--year-range", type=str, default=None, help="e.g. 2018-2020 or 2024")
    parser.add_argument("--current-year", action="store_true", help="Limit to the current year")
    parser.add_argument("--limit", type=int, default=None, help="Cap the number of targets")
    parser.add_argument(
        "--oldest-first",
        action="store_true",
        help="Backfill order; the default takes the most recent races first",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()

    need = {k.strip() for k in args.need.split(",") if k.strip()}
    unknown = need - set(KINDS)
    if unknown:
        print(f"Unknown --need value(s): {', '.join(sorted(unknown))}", file=sys.stderr)
        return 2

    year_range = parse_year_range(args.year_range, current_year=args.current_year)

    db = SessionLocal()
    try:
        targets = find_targets(
            db,
            need=need,
            year_range=year_range,
            limit=args.limit,
            oldest_first=args.oldest_first,
        )
    finally:
        db.close()

    print(f"{len(targets)} race(s) missing lap data", file=sys.stderr)
    json.dump(
        {
            "generated_at": datetime.now(UTC).isoformat(timespec="seconds"),
            "count": len(targets),
            "targets": targets,
        },
        sys.stdout,
    )
    sys.stdout.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

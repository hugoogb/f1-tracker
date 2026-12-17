"""Which races still need lap data, read off the database.

Pure DB logic, no network and no argparse, so its callers can never disagree:
the OpenF1 ingest (what it fetches), `scripts/lap_backlog.py` (the Monday
report) and `/api/ops/status` (what the status page reports as outstanding).
A backlog number on a page that did not come from this function would drift
away from the one the ingest acts on, and the page would be quietly lying.

It lives under `src/` rather than in the script because `scripts/` is a CLI
entry point — importing one pulls in its argparse and its `sys.path` surgery,
which the API has no business doing.
"""

from datetime import date

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models import Race
from src.ingestion.lap_times import FIRST_LAP_DATA_YEAR, races_with_lap_times
from src.ingestion.qualifying_sectors import (
    races_with_quali_results,
    races_with_quali_sectors,
)
from src.ingestion.race_conditions import FIRST_CONDITIONS_YEAR, races_with_race_control

KIND_LAPS = "laps"
KIND_QUALI_SECTORS = "quali_sectors"
KIND_CONDITIONS = "conditions"
KINDS = (KIND_LAPS, KIND_QUALI_SECTORS, KIND_CONDITIONS)


def find_targets(
    db: Session,
    need: set[str],
    year_range: tuple[int, int] | None = None,
    limit: int | None = None,
    oldest_first: bool = False,
) -> list[dict]:
    """List races missing any of the requested data (laps, qualifying sectors, conditions), newest first by default."""
    have_laps = races_with_lap_times(db) if KIND_LAPS in need else set()
    have_sectors = races_with_quali_sectors(db) if KIND_QUALI_SECTORS in need else set()
    have_quali = races_with_quali_results(db) if KIND_QUALI_SECTORS in need else set()
    have_conditions = races_with_race_control(db) if KIND_CONDITIONS in need else set()

    min_year = max(FIRST_LAP_DATA_YEAR, year_range[0]) if year_range else FIRST_LAP_DATA_YEAR
    query = select(Race).where(Race.season_year >= min_year)
    if year_range:
        query = query.where(Race.season_year <= year_range[1])
    query = query.order_by(Race.season_year.desc(), Race.round.desc())
    if oldest_first:
        query = query.order_by(None).order_by(Race.season_year, Race.round)

    today = date.today()
    targets: list[dict] = []
    for race in db.execute(query).scalars():
        if race.date and race.date > today:
            continue

        missing = []
        if KIND_LAPS in need and race.id not in have_laps:
            missing.append(KIND_LAPS)
        if KIND_QUALI_SECTORS in need and race.id in have_quali and race.id not in have_sectors:
            missing.append(KIND_QUALI_SECTORS)
        if (
            KIND_CONDITIONS in need
            and race.season_year >= FIRST_CONDITIONS_YEAR
            and race.id not in have_conditions
        ):
            missing.append(KIND_CONDITIONS)
        if not missing:
            continue

        targets.append(
            {
                "race_id": race.id,
                "year": race.season_year,
                "round": race.round,
                "date": race.date.isoformat() if race.date else None,
                "need": missing,
            }
        )
        if limit is not None and len(targets) >= limit:
            break

    return targets

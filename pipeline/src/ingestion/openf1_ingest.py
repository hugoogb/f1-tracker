"""Lap times, qualifying sectors and race conditions from OpenF1, fetched and written on the server (2023+).

The weekly `ingest` task runs these (`seed.py --openf1`): OpenF1 answers the VPS, needs no
account and carries every session since 2023, so new races arrive without a laptop. They walk
`find_targets()`, the backlog `/api/ops/status` reports, clamped to OpenF1's years.

A session OpenF1 has not published yet comes back empty and simply stays outstanding for the
next run. A network failure ends the run rather than walking the rest of the list into it.
"""

from datetime import date

import requests

from src.ingestion.base import (
    BaseIngestor,
    build_abbr_to_driver_id,
    is_interrupted,
    race_entrant_codes,
)
from src.ingestion.lap_targets import (
    KIND_CONDITIONS,
    KIND_LAPS,
    KIND_QUALI_SECTORS,
    find_targets,
)
from src.ingestion.lap_times import write_lap_rows
from src.ingestion.openf1 import (
    FIRST_OPENF1_YEAR,
    OpenF1Client,
    fetch_qualifying_bests,
    fetch_race_conditions,
    fetch_race_laps,
)
from src.ingestion.qualifying_sectors import write_quali_sectors
from src.ingestion.race_conditions import write_race_conditions


def openf1_year_range(year_range: tuple[int, int] | None) -> tuple[int, int] | None:
    """The requested range clamped to the seasons OpenF1 has, or None if it has none of them."""
    low, high = year_range if year_range else (FIRST_OPENF1_YEAR, date.today().year)
    low = max(low, FIRST_OPENF1_YEAR)
    return (low, high) if low <= high else None


class _OpenF1SessionIngestor(BaseIngestor):
    kind: str
    noun: str
    written: str

    def __init__(self, db, client: OpenF1Client | None = None):
        super().__init__(db)
        self.client = client or OpenF1Client()

    def fetch(self, year: int, race_date: date) -> tuple[list[str], object]:
        raise NotImplementedError

    def write(self, race_id: str, data, abbr_to_id: dict[str, str]) -> int:
        raise NotImplementedError

    def ingest(self, year_range: tuple[int, int] | None = None) -> None:
        years = openf1_year_range(year_range)
        if years is None:
            self.log(f"No seasons from {FIRST_OPENF1_YEAR} in range, nothing to fetch")
            return
        targets = find_targets(self.db, {self.kind}, year_range=years, oldest_first=True)
        if not targets:
            self.log(f"No {self.noun} outstanding")
            return
        self.log(f"{len(targets)} race(s) outstanding for {self.noun}")

        fetched = 0
        records = 0
        for target in targets:
            if is_interrupted():
                break
            year, rnd, race_id = target["year"], target["round"], target["race_id"]
            label = f"{year} R{rnd}"
            if not target["date"]:
                self.log(f"{label}: no race date, cannot find the session")
                continue
            try:
                abbrs, data = self.fetch(year, date.fromisoformat(target["date"]))
                if not data:
                    self.log(f"{label}: OpenF1 has no {self.noun} yet")
                    continue

                abbr_to_id = build_abbr_to_driver_id(abbrs, race_entrant_codes(self.db, race_id))
                if not abbr_to_id:
                    self.log(f"{label}: no driver mapping available")
                    continue

                race_records = self.write(race_id, data, abbr_to_id)
                self.db.commit()
                records += race_records
                fetched += 1
                self.log(f"{label}: {race_records} {self.written}")
            except InterruptedError:
                raise
            except requests.RequestException as e:
                self.db.rollback()
                self.log(f"{label}: OpenF1 request failed ({e}), stopping. The next run retries.")
                break
            except Exception as e:
                self.db.rollback()
                self.log(f"{self.noun.capitalize()} {label}: ERROR - {e}")

        self.log(f"{records} {self.written} from {fetched} race(s)")


class OpenF1LapTimeIngestor(_OpenF1SessionIngestor):
    kind = KIND_LAPS
    noun = "lap times"
    written = "lap times ingested"

    def fetch(self, year, race_date):
        return fetch_race_laps(self.client, year, race_date)

    def write(self, race_id, data, abbr_to_id):
        return write_lap_rows(self.db, race_id, data, abbr_to_id)


class OpenF1QualifyingSectorIngestor(_OpenF1SessionIngestor):
    kind = KIND_QUALI_SECTORS
    noun = "qualifying sectors"
    written = "qualifying results updated"

    def fetch(self, year, race_date):
        return fetch_qualifying_bests(self.client, year, race_date)

    def write(self, race_id, data, abbr_to_id):
        return write_quali_sectors(self.db, race_id, data, abbr_to_id)


class OpenF1ConditionsIngestor(_OpenF1SessionIngestor):
    kind = KIND_CONDITIONS
    noun = "race conditions"
    written = "race control and weather rows ingested"

    def fetch(self, year, race_date):
        return fetch_race_conditions(self.client, year, race_date)

    def write(self, race_id, data, abbr_to_id):
        return write_race_conditions(self.db, race_id, data, abbr_to_id)

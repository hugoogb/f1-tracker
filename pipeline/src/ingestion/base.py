"""Shared ingestion plumbing.

The core dataset arrives as a single f1db release download (see
`src/ingestion/f1db.py`), so there is no API pagination or request throttling
left for it. What remains here is the database side of the lap data ingest:
mapping a session's driver abbreviations onto our driver ids. OpenF1's own
request pacing lives with its client in `src/ingestion/openf1.py`.
"""

import logging
from abc import ABC, abstractmethod
from collections.abc import Iterable

from sqlalchemy import select
from sqlalchemy.orm import Session

from src.db.models import Driver, RaceResult

logger = logging.getLogger(__name__)

_interrupted = False


def set_interrupted() -> None:
    global _interrupted
    _interrupted = True


def is_interrupted() -> bool:
    return _interrupted


def build_abbr_to_driver_id(
    abbrs: Iterable[str],
    code_to_id: dict[str, str],
) -> dict[str, str]:
    """Map session driver abbreviations to database driver ids.

    Timing feeds identify a driver by number and three-letter code, neither of
    which is our f1db-derived ref, so drivers are matched on the code.
    `code_to_id` must be scoped to the entrants of the race being loaded —
    codes are unique within a session but reused across eras.
    """
    return {str(abbr): code_to_id[str(abbr)] for abbr in abbrs if str(abbr) in code_to_id}


def race_entrant_codes(db: Session, race_id: str) -> dict[str, str]:
    """Map driver code -> driver_id for the drivers entered in one race."""
    rows = db.execute(
        select(Driver.code, Driver.id)
        .join(RaceResult, RaceResult.driver_id == Driver.id)
        .where(RaceResult.race_id == race_id, Driver.code.isnot(None))
    ).all()
    return {code: driver_id for code, driver_id in rows}


class BaseIngestor(ABC):
    def __init__(self, db: Session):
        self.db = db

    @abstractmethod
    def ingest(self) -> None:
        pass

    def log(self, message: str) -> None:
        logger.info(f"[{self.__class__.__name__}] {message}")

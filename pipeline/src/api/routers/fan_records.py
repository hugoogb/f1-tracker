from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from itertools import groupby
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import select
from sqlalchemy.orm import Session

from src.api.constants import MAX_RECORD_LIMIT
from src.api.serializers import driver_summary
from src.db.database import get_db
from src.db.models import Driver, QualifyingResult, Race, RaceResult
from src.db.queries import race_has_happened, started_race

router = APIRouter()

DEFAULT_FAN_RECORD_LIMIT = 25
MIN_POLES = 10
MIN_STREAK = 2

FanRecord = Literal[
    "most-podiums-without-a-win",
    "most-starts-before-first-win",
    "longest-winning-streak",
    "longest-podium-streak",
    "longest-points-streak",
    "youngest-race-winners",
    "oldest-race-winners",
    "best-pole-to-win-conversion",
]

SHARED_CAR_NOTE = (
    "In the 1950s and early 1960s drivers could share a car or switch cars mid-race. The data "
    "keeps one result per driver and race, so a shared win, podium or points finish from those "
    "years can be missing."
)
STREAK_NOTE = (
    "A streak counts consecutive Grands Prix the driver started, across seasons. A race they "
    "missed neither breaks the streak nor adds to it; the Missed column counts those. "
    "Retirements and disqualifications do break it. One row per driver, showing their longest."
)
ACTIVE_NOTE = (
    "Active means unbroken at the driver's latest start, for drivers who have raced in the "
    "latest season."
)


@dataclass(frozen=True)
class Start:
    index: int
    position: int | None
    points: float
    number: int | None


@dataclass(frozen=True)
class RaceLog:
    races: list[Race]
    starts: dict[str, list[Start]]
    winners: dict[int, set[str]]

    def ref(self, index: int) -> dict:
        race = self.races[index]
        return {
            "year": race.season_year,
            "round": race.round,
            "name": race.name,
            "date": str(race.date) if race.date else None,
        }

    def unrecorded_wins(self) -> dict[str, list[int]]:
        out: dict[str, list[int]] = defaultdict(list)
        cars: dict[tuple[int, int], list[str]] = defaultdict(list)
        for driver_id, starts in self.starts.items():
            for s in starts:
                if s.index not in self.winners and s.number is not None:
                    cars[(s.index, s.number)].append(driver_id)
        for (index, _), drivers in sorted(cars.items()):
            if len(drivers) > 1:
                for driver_id in drivers:
                    out[driver_id].append(index)
        return out


def _load(db: Session) -> RaceLog:
    raced = select(RaceResult.race_id).distinct()
    today = date.today()
    races = [
        r
        for r in db.execute(
            select(Race).where(Race.id.in_(raced)).order_by(Race.season_year, Race.round)
        ).scalars()
        if race_has_happened(r, today)
    ]
    index_of = {r.id: i for i, r in enumerate(races)}
    starts: dict[str, list[Start]] = defaultdict(list)
    winners: dict[int, set[str]] = defaultdict(set)
    for race_id, driver_id, position, points, number in db.execute(
        select(
            RaceResult.race_id,
            RaceResult.driver_id,
            RaceResult.position,
            RaceResult.points,
            RaceResult.number,
        ).where(started_race())
    ).all():
        index = index_of.get(race_id)
        if index is None:
            continue
        starts[driver_id].append(Start(index, position, points or 0, number))
        if position == 1:
            winners[index].add(driver_id)
    for rows in starts.values():
        rows.sort(key=lambda s: s.index)
    return RaceLog(races, dict(starts), dict(winners))


def _won(start: Start) -> bool:
    return start.position == 1


def _podium(start: Start) -> bool:
    return start.position is not None and start.position <= 3


def _scored(start: Start) -> bool:
    return start.points > 0


def _podiums_without_win(log: RaceLog) -> tuple[list[dict], list[dict]]:
    unrecorded = log.unrecorded_wins()
    rows, omitted = [], []
    for driver_id, starts in log.starts.items():
        podiums = [s.index for s in starts if _podium(s)]
        if not podiums or any(_won(s) for s in starts):
            continue
        if driver_id in unrecorded:
            omitted.append(
                {"id": driver_id, "key": (-len(podiums),), "race": unrecorded[driver_id][0]}
            )
            continue
        rows.append(
            {
                "id": driver_id,
                "key": (-len(podiums),),
                "order": (len(starts),),
                "value": len(podiums),
                "starts": len(starts),
                "firstRace": podiums[0],
                "lastRace": podiums[-1],
            }
        )
    return rows, omitted


def _starts_before_first_win(log: RaceLog) -> tuple[list[dict], list[dict]]:
    unrecorded = log.unrecorded_wins()
    rows, omitted = [], []
    for driver_id, starts in log.starts.items():
        won_at = next((s.index for s in starts if _won(s)), None)
        if won_at is None:
            continue
        before = sum(s.index < won_at for s in starts)
        doubtful = [i for i in unrecorded.get(driver_id, []) if i < won_at]
        if doubtful:
            omitted.append({"id": driver_id, "key": (-before,), "race": doubtful[0]})
            continue
        rows.append(
            {
                "id": driver_id,
                "key": (-before,),
                "order": (won_at,),
                "value": before,
                "firstRace": starts[0].index,
                "race": won_at,
            }
        )
    return rows, omitted


def _streak_row(log: RaceLog, driver_id: str, run: list[Start], active: bool) -> dict:
    first, last = run[0].index, run[-1].index
    return {
        "id": driver_id,
        "key": (-len(run),),
        "order": (first,),
        "value": len(run),
        "missedRaces": last - first + 1 - len(run),
        "active": active,
        "firstRace": first,
        "lastRace": last,
    }


def _streaks(log: RaceLog, counts: Callable[[Start], bool]) -> tuple[list[dict], list[dict]]:
    rows, running = [], []
    latest_year = log.races[-1].season_year if log.races else None
    for driver_id, starts in log.starts.items():
        runs = [list(g) for hit, g in groupby(starts, key=counts) if hit]
        if not runs:
            continue
        current = (
            runs[-1]
            if runs[-1][-1] is starts[-1] and log.races[starts[-1].index].season_year == latest_year
            else None
        )
        best = max(reversed(runs), key=len)
        if len(best) >= MIN_STREAK:
            rows.append(_streak_row(log, driver_id, best, best is current))
        if current and len(current) >= MIN_STREAK:
            running.append(_streak_row(log, driver_id, current, True))
    longest = min((r["key"] for r in running), default=None)
    return rows, [r for r in running if r["key"] == longest]


def age_on(born: date, day: date) -> tuple[int, int]:
    def birthday(year: int) -> date:
        try:
            return born.replace(year=year)
        except ValueError:
            return date(year, 3, 1)

    last = birthday(day.year)
    if last > day:
        last = birthday(day.year - 1)
    return last.year - born.year, (day - last).days


def _winner_ages(
    youngest: bool,
) -> Callable[[RaceLog, dict[str, date]], tuple[list[dict], list[dict]]]:
    pick = min if youngest else max

    def key(years: int, days: int) -> tuple[int, int]:
        return (years, days) if youngest else (-years, -days)

    def build(log: RaceLog, born: dict[str, date]) -> tuple[list[dict], list[dict]]:
        unrecorded = log.unrecorded_wins()
        rows, omitted = [], []
        for driver_id, starts in log.starts.items():
            if driver_id not in born:
                continue
            wins = [s.index for s in starts if _won(s) and log.races[s.index].date]
            doubtful = [i for i in unrecorded.get(driver_id, []) if log.races[i].date]
            if doubtful and (not wins or pick(doubtful + wins) not in wins):
                index = pick(doubtful)
                years, days = age_on(born[driver_id], log.races[index].date)
                omitted.append(
                    {
                        "id": driver_id,
                        "key": key(years, days),
                        "race": index,
                        "value": years,
                        "days": days,
                    }
                )
                continue
            if not wins:
                continue
            index = pick(wins)
            years, days = age_on(born[driver_id], log.races[index].date)
            rows.append(
                {
                    "id": driver_id,
                    "key": key(years, days),
                    "order": (index,),
                    "value": years,
                    "days": days,
                    "race": index,
                }
            )
        return rows, omitted

    return build


def _pole_conversion(db: Session, log: RaceLog) -> list[dict]:
    index_of = {r.id: i for i, r in enumerate(log.races)}
    poles: dict[str, list[int]] = defaultdict(list)
    for race_id, driver_id in db.execute(
        select(QualifyingResult.race_id, QualifyingResult.driver_id).where(
            QualifyingResult.position == 1
        )
    ).all():
        index = index_of.get(race_id)
        if index is not None and index in log.winners:
            poles[driver_id].append(index)
    rows = []
    for driver_id, indexes in poles.items():
        if len(indexes) < MIN_POLES:
            continue
        won = sum(driver_id in log.winners[i] for i in indexes)
        rate = won / len(indexes)
        rows.append(
            {
                "id": driver_id,
                "key": (-rate,),
                "order": (-len(indexes),),
                "value": rate,
                "poles": len(indexes),
                "wins": won,
            }
        )
    return rows


RECORDS: dict[str, dict] = {
    "most-podiums-without-a-win": {
        "label": "Podiums",
        "format": "integer",
        "build": _podiums_without_win,
        "notes": [
            "Top-three finishes by drivers who have never won a Grand Prix. Sprints are not "
            "counted.",
            SHARED_CAR_NOTE,
        ],
    },
    "most-starts-before-first-win": {
        "label": "Starts before win",
        "format": "integer",
        "build": _starts_before_first_win,
        "notes": [
            "Grands Prix started before the first one won. The winning start is not included, so "
            "a driver shown with 100 won on start 101. Entries that did not start the race do "
            "not count.",
            "Drivers who have never won are not listed.",
        ],
    },
    "longest-winning-streak": {
        "label": "Wins in a row",
        "format": "integer",
        "streak": _won,
        "notes": [STREAK_NOTE, ACTIVE_NOTE, SHARED_CAR_NOTE],
    },
    "longest-podium-streak": {
        "label": "Podiums in a row",
        "format": "integer",
        "streak": _podium,
        "notes": [STREAK_NOTE, ACTIVE_NOTE, SHARED_CAR_NOTE],
    },
    "longest-points-streak": {
        "label": "Points finishes in a row",
        "format": "integer",
        "streak": _scored,
        "notes": [
            STREAK_NOTE,
            "Only Grand Prix points count. Sprint points neither extend a streak nor save one.",
            "Points have not always gone as deep: the top five scored until 1959, the top six "
            "until 2002, the top eight until 2009 and the top ten since, so long streaks are "
            "easier now.",
            ACTIVE_NOTE,
            SHARED_CAR_NOTE,
        ],
    },
    "youngest-race-winners": {
        "label": "Age",
        "format": "age",
        "build": _winner_ages(youngest=True),
        "notes": ["Age on the day of the driver's first Grand Prix win. One row per driver."],
    },
    "oldest-race-winners": {
        "label": "Age",
        "format": "age",
        "build": _winner_ages(youngest=False),
        "notes": ["Age on the day of the driver's most recent Grand Prix win. One row per driver."],
    },
    "best-pole-to-win-conversion": {
        "label": "Conversion",
        "format": "percent",
        "notes": [
            f"Share of pole positions turned into a win, for drivers with at least {MIN_POLES} "
            "poles.",
            "Pole goes to the driver classified first in qualifying, even if a penalty then moved "
            "them down the grid or they did not start the race. Poles at races with no recorded "
            "winner are left out.",
            SHARED_CAR_NOTE,
        ],
    },
}


def _ranks(rows: list[dict]) -> list[int]:
    ranks: list[int] = []
    for i, row in enumerate(rows):
        ranks.append(ranks[-1] if i and row["key"] == rows[i - 1]["key"] else i + 1)
    return ranks


def _birth_dates(db: Session) -> dict[str, date]:
    return {
        driver_id: born
        for driver_id, born in db.execute(
            select(Driver.id, Driver.date_of_birth).where(Driver.date_of_birth.is_not(None))
        ).all()
    }


@router.get("/fan-records/{record}")
def get_fan_record(
    record: FanRecord,
    limit: int = Query(DEFAULT_FAN_RECORD_LIMIT, ge=1, le=MAX_RECORD_LIMIT),
    db: Session = Depends(get_db),
):
    spec = RECORDS[record]
    log = _load(db)
    omitted: list[dict] = []
    running: list[dict] = []
    if spec["format"] == "percent":
        rows = _pole_conversion(db, log)
    elif spec["format"] == "age":
        rows, omitted = spec["build"](log, _birth_dates(db))
    elif "streak" in spec:
        rows, running = _streaks(log, spec["streak"])
    else:
        rows, omitted = spec["build"](log)

    rows.sort(key=lambda r: (r["key"], r["order"], r["id"]))
    ranked = list(zip(_ranks(rows), rows, strict=True))[:limit]
    if len(rows) > limit:
        omitted = [o for o in omitted if o["key"] <= ranked[-1][1]["key"]]
    running.sort(key=lambda r: (r["order"], r["id"]))
    ids = {r["id"] for r in [*(row for _, row in ranked), *omitted, *running]}
    drivers = {d.id: d for d in db.execute(select(Driver).where(Driver.id.in_(ids))).scalars()}

    def serialise(row: dict) -> dict:
        out = {"driver": driver_summary(drivers[row["id"]])}
        for field, value in row.items():
            if field in ("firstRace", "lastRace", "race"):
                out[field] = log.ref(value)
            elif field not in ("id", "key", "order"):
                out[field] = value
        return out

    return {
        "record": record,
        "label": spec["label"],
        "format": spec["format"],
        "minPoles": MIN_POLES if spec["format"] == "percent" else None,
        "notes": spec["notes"],
        "data": [{"rank": rank, **serialise(row)} for rank, row in ranked],
        "omitted": [serialise(o) for o in sorted(omitted, key=lambda o: (o["race"], o["id"]))],
        "running": [serialise(r) for r in running],
        "total": len(rows),
    }

import math
from typing import Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import Float, cast, func, select, tuple_
from sqlalchemy.orm import Session
from sqlalchemy.sql import Subquery

from src.api.constants import (
    DEFAULT_EXPLORE_LIMIT,
    DEFAULT_EXPLORE_MIN_STARTS,
    DEFAULT_RECORD_LIMIT,
    FIRST_CONSTRUCTORS_CHAMPIONSHIP,
    FIRST_LAP_DATA_SEASON,
    MAX_RECORD_LIMIT,
)
from src.api.eras import era_payload, resolve_era
from src.api.pagination import paginate_rows
from src.api.serializers import constructor_summary, driver_summary
from src.db.database import get_db
from src.db.models import (
    Constructor,
    ConstructorStanding,
    Driver,
    DriverStanding,
    LapTime,
    QualifyingResult,
    Race,
    RaceResult,
)
from src.db.queries import cars_classified, final_round_race_ids, started_race

router = APIRouter()


@router.get("/records")
def get_records(
    limit: int = Query(DEFAULT_RECORD_LIMIT, ge=1, le=MAX_RECORD_LIMIT),
    db: Session = Depends(get_db),
):

    most_wins = db.execute(
        select(RaceResult.driver_id, func.count().label("count"))
        .where(RaceResult.position == 1)
        .group_by(RaceResult.driver_id)
        .order_by(func.count().desc())
        .limit(limit)
    ).all()

    most_podiums = db.execute(
        select(RaceResult.driver_id, func.count().label("count"))
        .where(RaceResult.position <= 3)
        .group_by(RaceResult.driver_id)
        .order_by(func.count().desc())
        .limit(limit)
    ).all()

    most_poles = db.execute(
        select(
            QualifyingResult.driver_id,
            func.count().label("count"),
        )
        .where(QualifyingResult.position == 1)
        .group_by(QualifyingResult.driver_id)
        .order_by(func.count().desc())
        .limit(limit)
    ).all()

    most_starts = db.execute(
        select(RaceResult.driver_id, func.count().label("count"))
        .where(started_race())
        .group_by(RaceResult.driver_id)
        .order_by(func.count().desc())
        .limit(limit)
    ).all()

    most_championships = db.execute(
        select(
            DriverStanding.driver_id,
            func.count().label("count"),
        )
        .where(
            DriverStanding.position == 1,
            DriverStanding.race_id.in_(final_round_race_ids()),
        )
        .group_by(DriverStanding.driver_id)
        .order_by(func.count().desc())
        .limit(limit)
    ).all()

    most_fastest_laps = db.execute(
        select(
            Race.fastest_lap_driver_id,
            func.count().label("count"),
        )
        .where(Race.fastest_lap_driver_id.isnot(None))
        .group_by(Race.fastest_lap_driver_id)
        .order_by(func.count().desc())
        .limit(limit)
    ).all()

    constructor_wins = db.execute(
        select(RaceResult.constructor_id, cars_classified(1).label("count"))
        .where(RaceResult.position == 1)
        .group_by(RaceResult.constructor_id)
        .order_by(cars_classified(1).desc())
        .limit(limit)
    ).all()

    most_constructor_champs = db.execute(
        select(
            ConstructorStanding.constructor_id,
            func.count().label("count"),
        )
        .where(
            ConstructorStanding.position == 1,
            ConstructorStanding.race_id.in_(final_round_race_ids()),
            ConstructorStanding.race_id.in_(
                select(Race.id).where(Race.season_year >= FIRST_CONSTRUCTORS_CHAMPIONSHIP)
            ),
        )
        .group_by(ConstructorStanding.constructor_id)
        .order_by(func.count().desc())
        .limit(limit)
    ).all()

    all_driver_ids = set()
    for rows in [most_wins, most_podiums, most_poles, most_starts, most_championships]:
        for row in rows:
            all_driver_ids.add(row.driver_id)
    for row in most_fastest_laps:
        all_driver_ids.add(row.fastest_lap_driver_id)

    all_constructor_ids = set()
    for rows in [constructor_wins, most_constructor_champs]:
        for row in rows:
            all_constructor_ids.add(row.constructor_id)

    driver_map = {}
    if all_driver_ids:
        drivers = db.execute(select(Driver).where(Driver.id.in_(all_driver_ids))).scalars().all()
        driver_map = {d.id: d for d in drivers}

    constructor_map = {}
    if all_constructor_ids:
        constructors = (
            db.execute(select(Constructor).where(Constructor.id.in_(all_constructor_ids)))
            .scalars()
            .all()
        )
        constructor_map = {c.id: c for c in constructors}

    def _resolve_driver(rows):
        return [
            {"driver": driver_summary(driver_map[row.driver_id]), "count": row.count}
            for row in rows
            if row.driver_id in driver_map
        ]

    def _resolve_fastest_lap_driver(rows):
        return [
            {
                "driver": driver_summary(driver_map[row.fastest_lap_driver_id]),
                "count": row.count,
            }
            for row in rows
            if row.fastest_lap_driver_id in driver_map
        ]

    def _resolve_constructor(rows):
        return [
            {
                "constructor": constructor_summary(constructor_map[row.constructor_id]),
                "count": row.count,
            }
            for row in rows
            if row.constructor_id in constructor_map
        ]

    return {
        "drivers": {
            "mostWins": _resolve_driver(most_wins),
            "mostPodiums": _resolve_driver(most_podiums),
            "mostPoles": _resolve_driver(most_poles),
            "mostStarts": _resolve_driver(most_starts),
            "mostChampionships": _resolve_driver(most_championships),
            "mostFastestLaps": _resolve_fastest_lap_driver(most_fastest_laps),
        },
        "constructors": {
            "mostWins": _resolve_constructor(constructor_wins),
            "mostChampionships": _resolve_constructor(most_constructor_champs),
        },
    }


ExploreEntity = Literal["driver", "constructor"]
ExploreCategory = Literal[
    "wins",
    "poles",
    "podiums",
    "fastest_laps",
    "starts",
    "championships",
    "points",
    "win_rate",
    "podium_rate",
    "avg_finish",
    "avg_qualifying",
    "races_led",
]

_RATE_CATEGORIES = frozenset({"win_rate", "podium_rate"})
_AVERAGE_CATEGORIES = frozenset({"avg_finish", "avg_qualifying"})

_SAMPLE_LABELS = {
    "avg_finish": "Classified finishes",
    "avg_qualifying": "Qualifying results",
    "races_led": "Races with lap data",
}

_CATEGORY_META: dict[str, tuple[str, str]] = {
    "wins": ("Wins", "integer"),
    "poles": ("Poles", "integer"),
    "podiums": ("Podiums", "integer"),
    "fastest_laps": ("Fastest laps", "integer"),
    "starts": ("Starts", "integer"),
    "championships": ("Championships", "integer"),
    "points": ("Points scored", "decimal"),
    "win_rate": ("Win rate", "percent"),
    "podium_rate": ("Podium rate", "percent"),
    "avg_finish": ("Average finish", "average"),
    "avg_qualifying": ("Average qualifying", "average"),
    "races_led": ("Races led since 2018", "integer"),
}


def _starts_subquery(entity: str, year_clauses: list) -> Subquery:
    """How many times each competitor lined up, within the year range.

    For a constructor this counts car entries rather than races, because that is
    the denominator its wins and podiums are drawn from — a two-car team can
    take two podiums from one race, and a rate over races could then exceed
    100%. It is labelled "entries" everywhere it surfaces.
    """
    column = RaceResult.driver_id if entity == "driver" else RaceResult.constructor_id
    return (
        select(column.label("entity_id"), func.count().label("starts"))
        .join(Race, RaceResult.race_id == Race.id)
        .where(*year_clauses, started_race())
        .group_by(column)
        .subquery()
    )


def _races_with_lap_data() -> Any:
    return select(LapTime.race_id).where(LapTime.position.isnot(None)).distinct()


def _sample_subquery(entity: str, category: str, year_clauses: list) -> Subquery:
    model = QualifyingResult if category == "avg_qualifying" else RaceResult
    column = model.driver_id if entity == "driver" else model.constructor_id
    if category == "races_led":
        size = func.count(func.distinct(model.race_id))
        extra = [started_race(), model.race_id.in_(_races_with_lap_data())]
    else:
        size = func.count(model.position)
        extra = [model.position.isnot(None)]
    return (
        select(column.label("entity_id"), size.label("sample"))
        .join(Race, model.race_id == Race.id)
        .where(*year_clauses, *extra)
        .group_by(column)
        .subquery()
    )


def _lap_data_coverage(db: Session, year_clauses: list) -> dict:
    def races(*extra: Any) -> int:
        return (
            db.execute(
                select(func.count(func.distinct(RaceResult.race_id)))
                .join(Race, RaceResult.race_id == Race.id)
                .where(*year_clauses, *extra)
            ).scalar()
            or 0
        )

    has_laps = Race.id.in_(_races_with_lap_data())
    last = db.execute(
        select(Race.season_year, Race.round, Race.name)
        .where(*year_clauses, has_laps)
        .order_by(Race.season_year.desc(), Race.round.desc())
        .limit(1)
    ).first()
    return {
        "firstSeason": FIRST_LAP_DATA_SEASON,
        "racesCovered": races(has_laps),
        "racesRaced": races(),
        "racesRacedSinceFirstSeason": races(Race.season_year >= FIRST_LAP_DATA_SEASON),
        "lastRaceCovered": {"year": last.season_year, "round": last.round, "name": last.name}
        if last
        else None,
    }


def _default_floor(db: Session, year_clauses: list) -> int:
    raced = db.execute(
        select(func.count(func.distinct(RaceResult.race_id)))
        .join(Race, RaceResult.race_id == Race.id)
        .where(*year_clauses)
    ).scalar()
    return max(1, min(DEFAULT_EXPLORE_MIN_STARTS, math.ceil((raced or 0) / 2)))


def _metric_subquery(entity: str, category: str, year_clauses: list) -> Subquery:
    """entity_id -> the raw count (or sum) behind one category.

    Every branch filters on `races.season_year`, the season a result belongs to,
    rather than on a race date — a championship is a fact about a season.
    """
    is_driver = entity == "driver"
    result_column = RaceResult.driver_id if is_driver else RaceResult.constructor_id

    def from_results(agg, *extra) -> Subquery:
        return (
            select(result_column.label("entity_id"), agg.label("metric"))
            .join(Race, RaceResult.race_id == Race.id)
            .where(*year_clauses, *extra)
            .group_by(result_column)
            .subquery()
        )

    if category in ("wins", "win_rate"):
        return from_results(
            func.count() if is_driver else cars_classified(1), RaceResult.position == 1
        )
    if category in ("podiums", "podium_rate"):
        return from_results(
            func.count() if is_driver else cars_classified(3), RaceResult.position <= 3
        )
    if category == "points":
        return from_results(func.coalesce(func.sum(RaceResult.points), 0.0))
    if category == "avg_finish":
        return from_results(func.avg(RaceResult.position), RaceResult.position.isnot(None))
    if category == "races_led":
        led = select(LapTime.race_id, LapTime.driver_id).where(LapTime.position == 1)
        return from_results(
            func.count(func.distinct(RaceResult.race_id)),
            tuple_(RaceResult.race_id, RaceResult.driver_id).in_(led),
        )
    if category == "avg_qualifying":
        quali_column = QualifyingResult.driver_id if is_driver else QualifyingResult.constructor_id
        return (
            select(
                quali_column.label("entity_id"),
                func.avg(QualifyingResult.position).label("metric"),
            )
            .join(Race, QualifyingResult.race_id == Race.id)
            .where(*year_clauses, QualifyingResult.position.isnot(None))
            .group_by(quali_column)
            .subquery()
        )
    if category == "poles":
        quali_column = QualifyingResult.driver_id if is_driver else QualifyingResult.constructor_id
        return (
            select(quali_column.label("entity_id"), func.count().label("metric"))
            .join(Race, QualifyingResult.race_id == Race.id)
            .where(*year_clauses, QualifyingResult.position == 1)
            .group_by(quali_column)
            .subquery()
        )
    if category == "fastest_laps":
        lap_column = Race.fastest_lap_driver_id if is_driver else Race.fastest_lap_constructor_id
        return (
            select(lap_column.label("entity_id"), func.count().label("metric"))
            .where(*year_clauses, lap_column.isnot(None))
            .group_by(lap_column)
            .subquery()
        )

    standing = DriverStanding if is_driver else ConstructorStanding
    standing_column = standing.driver_id if is_driver else standing.constructor_id
    return (
        select(standing_column.label("entity_id"), func.count().label("metric"))
        .join(Race, standing.race_id == Race.id)
        .where(
            *year_clauses,
            standing.position == 1,
            standing.race_id.in_(final_round_race_ids()),
            *([] if is_driver else [Race.season_year >= FIRST_CONSTRUCTORS_CHAMPIONSHIP]),
        )
        .group_by(standing_column)
        .subquery()
    )


def _races_led_note(entity: str, coverage: dict, year_from: int | None, year_to: int | None) -> str:
    first = coverage["firstSeason"]
    if coverage["racesCovered"] == 0:
        why = (
            f"There is no lap-by-lap data before {first}"
            if year_to is not None and year_to < first
            else "No lap-by-lap data is stored for these seasons"
        )
        return (
            f"{why}, so races led cannot be counted here. That is missing data, not zero races led."
        )

    start = max(first, year_from or first)
    if year_to is None:
        span = f"since {start}"
    elif year_to == start:
        span = f"in {start}"
    else:
        span = f"from {start} to {year_to}"
    last = coverage["lastRaceCovered"]
    counted = (
        "A race counts as led when the driver was in first place at the end of at least one lap."
        if entity == "driver"
        else "A race counts as led, once per team, when one of its cars was in first place at the "
        "end of at least one lap."
    )
    note = (
        f"{counted} Lap-by-lap data starts in {first} and covers {coverage['racesCovered']} of the "
        f"{coverage['racesRacedSinceFirstSeason']} races run {span}, up to the {last['year']} "
        f"{last['name']}."
    )
    if year_from is None or year_from < first:
        note += " Earlier seasons have no data and are left out, not counted as zero."
    return note


def _average_note(entity: str, category: str, floor: int) -> str:
    who = "drivers" if entity == "driver" else "constructors"
    if category == "avg_finish":
        over = (
            "classified finishes only"
            if entity == "driver"
            else "the classified finishes of all of a constructor's cars, not just its best one"
        )
        return (
            f"Mean finishing position over {over}, for {who} with at least {floor}. A retirement "
            "or disqualification has no finishing position and is left out, so the average "
            "flatters anyone who retired often."
        )
    over = (
        "every recorded qualifying result"
        if entity == "driver"
        else "the qualifying results of all of a constructor's cars, not just its best one"
    )
    return f"Mean qualifying position over {over}, for {who} with at least {floor}."


def _explore_note(entity: str, category: str, min_starts: int) -> str:
    """What the column actually means, in one sentence the UI can print."""
    denominator = "race starts" if entity == "driver" else "car entries"
    if category == "championships":
        return (
            "Titles come from the official standings after each season's final round, which "
            "carry f1db's own points. They are never re-derived from race results: until 1990 "
            "only part of a competitor's record counted towards the championship."
        )
    if category == "points":
        return (
            "Points scored in races, under whichever system was in force at the time — a win "
            "has been worth 8, 9, 10 and 25 points. Before 1991 a championship total was not "
            "the sum of a season's races, so this is a career tally and not a title-winning one."
        )
    if category in _AVERAGE_CATEGORIES:
        return _average_note(entity, category, min_starts)
    if category in _RATE_CATEGORIES:
        measure = "Wins" if category == "win_rate" else "Podium finishes"
        return (
            f"{measure} as a share of {denominator}, counting only competitors with at least "
            f"{min_starts} of them. Without that floor a single start and a single win would "
            "top the table."
        )
    if entity == "constructor":
        return "A constructor's entries count each car, so a two-car team enters twice per race."
    return "Counted from race results across the selected seasons."


@router.get("/records/explore")
def explore_records(
    entity: ExploreEntity = Query(..., description="Whose records to rank"),
    category: ExploreCategory = Query("wins", description="What to rank them by"),
    era: str | None = Query(
        None,
        description=(
            "A points-system id from /api/points-systems, used as a shorthand for the seasons "
            "it was in force. Mutually exclusive with year_from/year_to."
        ),
    ),
    year_from: int | None = Query(None, ge=1950, description="First season, inclusive"),
    year_to: int | None = Query(None, ge=1950, description="Last season, inclusive"),
    nationality: str | None = Query(
        None, description="Driver nationality, from /api/drivers/nationalities"
    ),
    country: str | None = Query(
        None, description="Constructor nationality, from /api/constructors/nationalities"
    ),
    min_starts: int | None = Query(
        None,
        ge=0,
        description=(
            "Minimum starts (drivers) or entries (constructors). For the averages, the minimum "
            "number of results the average rests on."
        ),
    ),
    ref: str | None = Query(
        None,
        description=(
            "One driver or constructor: returns its own row with its rank in the filtered "
            "ranking, or a null rank when it does not qualify for it."
        ),
    ),
    sort: Literal["asc", "desc"] | None = Query(
        None, description="Defaults to best first: asc for the averages, desc otherwise"
    ),
    page: int = Query(1, ge=1),
    limit: int = Query(DEFAULT_EXPLORE_LIMIT, ge=1, le=MAX_RECORD_LIMIT),
    db: Session = Depends(get_db),
):
    """A filterable, sortable view of the same records the curated tables show.

    The eras on offer are the points-system changes in `src/scoring.py`, because
    those are a documented fact about the sport rather than an invented boundary.
    Passing `era` is exactly equivalent to passing that system's year range.
    """
    era_system, year_from, year_to = resolve_era(era, year_from, year_to)

    year_clauses = []
    if year_from is not None:
        year_clauses.append(Race.season_year >= year_from)
    if year_to is not None:
        year_clauses.append(Race.season_year <= year_to)

    is_rate = category in _RATE_CATEGORIES
    is_average = category in _AVERAGE_CATEGORIES
    needs_floor = is_rate or is_average
    if min_starts is not None:
        floor = max(min_starts, 1) if needs_floor else min_starts
    else:
        floor = _default_floor(db, year_clauses) if needs_floor else 0
    sort = sort or ("asc" if is_average else "desc")

    model = Driver if entity == "driver" else Constructor
    starts_sq = _starts_subquery(entity, year_clauses)
    source = model.__table__.outerjoin(starts_sq, starts_sq.c.entity_id == model.id)
    starts_expr = func.coalesce(starts_sq.c.starts, 0)

    if category == "starts":
        value_expr = starts_sq.c.starts
    else:
        metric_sq = _metric_subquery(entity, category, year_clauses)
        source = source.outerjoin(metric_sq, metric_sq.c.entity_id == model.id)
        value_expr = metric_sq.c.metric
        if is_rate:
            value_expr = cast(func.coalesce(value_expr, 0), Float) / cast(starts_sq.c.starts, Float)

    has_sample = category in _SAMPLE_LABELS
    if has_sample:
        sample_sq = _sample_subquery(entity, category, year_clauses)
        source = source.outerjoin(sample_sq, sample_sq.c.entity_id == model.id)
        sample_expr = func.coalesce(sample_sq.c.sample, 0)
    else:
        sample_expr = starts_expr

    filters = [value_expr.isnot(None)]
    if floor > 0:
        filters.append((sample_expr if is_average else starts_expr) >= floor)
    if entity == "driver" and nationality:
        filters.append(Driver.nationality.ilike(nationality))
    if entity == "constructor" and country:
        filters.append(Constructor.nationality.ilike(country))

    value_col = value_expr.label("value")
    starts_col = starts_expr.label("starts")
    sample_col = sample_expr.label("sample")
    name_column = Driver.last_name if entity == "driver" else Constructor.name
    weight = sample_expr if is_average else starts_expr
    best_first = sort == ("asc" if is_average else "desc")
    ordered = [
        value_expr.asc() if sort == "asc" else value_expr.desc(),
        weight.desc() if best_first else weight.asc(),
        name_column.asc(),
        model.id.asc(),
    ]

    query = select(model, value_col, starts_col, sample_col).select_from(source)
    key = "driver" if entity == "driver" else "constructor"
    summarise = driver_summary if entity == "driver" else constructor_summary

    def serialize(row: Any, rank: int | None) -> dict:
        value: float | int | None
        if row.value is None:
            unknown = is_average or is_rate or (category == "races_led" and not row.sample)
            value = None if unknown else 0
        elif is_rate or is_average:
            value = round(float(row.value), 4)
        elif category == "points":
            value = round(float(row.value), 2)
        else:
            value = int(row.value)
        out = {
            "rank": rank,
            key: summarise(row[0]),
            "value": value,
            "starts": int(row.starts or 0),
        }
        if has_sample:
            out["sample"] = int(row.sample or 0)
        return out

    if ref is None:
        count_query = select(func.count()).select_from(source).where(*filters)
        rows = paginate_rows(
            db, query.where(*filters).order_by(*ordered), count_query, page, limit, serialize
        )
    else:
        row = db.execute(query.where(model.ref == ref)).first()
        if row is None:
            raise HTTPException(status_code=404, detail=f"No {entity} with ref '{ref}'.")
        ranking = (
            select(model.id.label("id"), func.row_number().over(order_by=ordered).label("rank"))
            .select_from(source)
            .where(*filters)
            .subquery()
        )
        rank = db.execute(select(ranking.c.rank).where(ranking.c.id == row[0].id)).scalar()
        rows = {"data": [serialize(row, rank)], "total": 1, "page": 1, "pageSize": limit}

    label, value_format = _CATEGORY_META[category]
    if category == "starts" and entity == "constructor":
        label = "Entries"

    coverage = _lap_data_coverage(db, year_clauses) if category == "races_led" else None
    return {
        "entity": entity,
        "category": category,
        "label": label,
        "format": value_format,
        "era": era_payload(era_system),
        "yearFrom": year_from,
        "yearTo": year_to,
        "nationality": nationality if entity == "driver" else country,
        "minStarts": floor,
        "sort": sort,
        "sampleLabel": _SAMPLE_LABELS.get(category),
        "coverage": coverage,
        "note": _races_led_note(entity, coverage, year_from, year_to)
        if coverage
        else _explore_note(entity, category, floor),
        **rows,
    }

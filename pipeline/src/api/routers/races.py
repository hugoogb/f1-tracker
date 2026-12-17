import statistics
from collections import defaultdict

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from src.api import race_conditions
from src.api.constants import CLEAN_LAP_THRESHOLD
from src.api.serializers import constructor_compact, driver_summary, race_schedule
from src.db.database import get_db
from src.db.models import (
    Driver,
    LapTime,
    PitStop,
    QualifyingResult,
    Race,
    RaceControlMessage,
    RaceResult,
    RaceWeather,
    SprintResult,
)
from src.db.queries import get_race_results

router = APIRouter()


def _seconds(milliseconds: float) -> str:
    """Milliseconds as a fixed-3dp second string, the unit the API speaks in."""
    return f"{milliseconds / 1000:.3f}"


def _cumulative_lap_times(race_id: str):
    """Elapsed race time per driver per lap, as a subquery.

    Shared by the positions reconstruction and the gap chart, which both need
    the same thing: how long each driver had been racing at the end of each lap.

    Fast-F1 leaves `time_millis` empty more often than it leaves the sectors
    empty, so the sum of the three stands in when it does. That matters: a
    cumulative total needs an unbroken chain from lap 1, so a single gap ends
    the driver's line there — without the fallback one missing lap early on
    could cut the whole field off within the first handful of laps. Laps past
    the first hole are dropped rather than silently added up across it, which
    would put the driver minutes ahead of where they really were.
    """
    lt = LapTime.__table__
    lap_ms = func.coalesce(
        lt.c.time_millis,
        lt.c.sector1_ms + lt.c.sector2_ms + lt.c.sector3_ms,
    )

    max_valid_lap = (
        select(
            lt.c.driver_id,
            func.coalesce(
                func.min(lt.c.lap_number).filter(lap_ms.is_(None)) - 1,
                func.max(lt.c.lap_number),
            ).label("max_valid"),
        )
        .where(lt.c.race_id == race_id)
        .group_by(lt.c.driver_id)
        .subquery()
    )

    return (
        select(
            lt.c.driver_id,
            lt.c.lap_number,
            func.sum(lap_ms)
            .over(partition_by=lt.c.driver_id, order_by=lt.c.lap_number)
            .label("cumulative_ms"),
        )
        .where(
            lt.c.race_id == race_id,
            lap_ms.isnot(None),
            lt.c.lap_number
            <= select(max_valid_lap.c.max_valid)
            .where(max_valid_lap.c.driver_id == lt.c.driver_id)
            .correlate_except(max_valid_lap)
            .scalar_subquery(),
        )
        .subquery()
    )


def _race_or_404(db: Session, year: int, round: int) -> Race:
    race = db.execute(
        select(Race).where(Race.season_year == year, Race.round == round)
    ).scalar_one_or_none()
    if not race:
        raise HTTPException(status_code=404, detail="Race not found")
    return race


@router.get("/seasons/{year}/races/{round}")
def get_race(year: int, round: int, db: Session = Depends(get_db)):
    race = _race_or_404(db, year, round)

    results = get_race_results(db, race.id)

    fastest_lap_data = None
    if race.fastest_lap_driver:
        fastest_lap_data = {
            "lapNumber": race.fastest_lap_number,
            "time": race.fastest_lap_time,
            "speed": race.fastest_lap_speed,
            "driver": {
                "ref": race.fastest_lap_driver.ref,
                "code": race.fastest_lap_driver.code,
                "firstName": race.fastest_lap_driver.first_name,
                "lastName": race.fastest_lap_driver.last_name,
            },
            "constructor": {
                "ref": race.fastest_lap_constructor.ref,
                "name": race.fastest_lap_constructor.name,
                "color": race.fastest_lap_constructor.color,
            }
            if race.fastest_lap_constructor
            else None,
        }

    return {
        "id": race.id,
        "round": race.round,
        "name": race.name,
        "date": str(race.date) if race.date else None,
        "schedule": race_schedule(race),
        "circuit": {
            "id": race.circuit.id,
            "ref": race.circuit.ref,
            "name": race.circuit.name,
            "location": race.circuit.location,
            "country": race.circuit.country,
            "countryCode": race.circuit.country_code,
        },
        "fastestLap": fastest_lap_data,
        "results": [
            {
                "position": r.position,
                "positionText": r.position_text,
                "grid": r.grid,
                "points": r.points,
                "laps": r.laps,
                "time": r.time_text,
                "fastestLapTime": r.fastest_lap_time,
                "status": r.status.description if r.status else None,
                "driver": driver_summary(r.driver),
                "constructor": constructor_compact(r.constructor),
            }
            for r in results
        ],
    }


@router.get("/seasons/{year}/races/{round}/qualifying")
def get_qualifying(year: int, round: int, db: Session = Depends(get_db)):
    race = _race_or_404(db, year, round)

    results = (
        db.execute(
            select(QualifyingResult)
            .where(QualifyingResult.race_id == race.id)
            .order_by(QualifyingResult.position)
        )
        .scalars()
        .all()
    )

    def _sector_data(driver, time_ms):
        if not driver or not time_ms:
            return None
        return {
            "timeMs": time_ms,
            "driver": {
                "ref": driver.ref,
                "code": driver.code,
                "firstName": driver.first_name,
                "lastName": driver.last_name,
            },
        }

    fastest_sectors = None
    if race.best_quali_s1_ms is not None:
        fastest_sectors = {
            "s1": _sector_data(race.best_quali_s1_driver, race.best_quali_s1_ms),
            "s2": _sector_data(race.best_quali_s2_driver, race.best_quali_s2_ms),
            "s3": _sector_data(race.best_quali_s3_driver, race.best_quali_s3_ms),
        }

    return {
        "raceId": race.id,
        "fastestSectors": fastest_sectors,
        "results": [
            {
                "position": r.position,
                "q1": r.q1,
                "q2": r.q2,
                "q3": r.q3,
                "sectors": {
                    "q1": {
                        "s1Ms": r.q1_s1_ms,
                        "s2Ms": r.q1_s2_ms,
                        "s3Ms": r.q1_s3_ms,
                    },
                    "q2": {
                        "s1Ms": r.q2_s1_ms,
                        "s2Ms": r.q2_s2_ms,
                        "s3Ms": r.q2_s3_ms,
                    },
                    "q3": {
                        "s1Ms": r.q3_s1_ms,
                        "s2Ms": r.q3_s2_ms,
                        "s3Ms": r.q3_s3_ms,
                    },
                }
                if r.q1_s1_ms is not None
                else None,
                "driver": driver_summary(r.driver),
                "constructor": constructor_compact(r.constructor),
            }
            for r in results
        ],
    }


@router.get("/seasons/{year}/races/{round}/sprint")
def get_sprint(year: int, round: int, db: Session = Depends(get_db)):
    race = _race_or_404(db, year, round)

    results = (
        db.execute(
            select(SprintResult)
            .where(SprintResult.race_id == race.id)
            .order_by(SprintResult.position)
        )
        .scalars()
        .all()
    )

    return {
        "raceId": race.id,
        "results": [
            {
                "position": r.position,
                "positionText": r.position_text,
                "grid": r.grid,
                "points": r.points,
                "laps": r.laps,
                "time": r.time_text,
                "status": r.status.description if r.status else None,
                "driver": driver_summary(r.driver),
                "constructor": constructor_compact(r.constructor),
            }
            for r in results
        ],
    }


@router.get("/seasons/{year}/races/{round}/pitstops")
def get_pitstops(year: int, round: int, db: Session = Depends(get_db)):
    race = _race_or_404(db, year, round)

    stops = (
        db.execute(
            select(PitStop)
            .where(PitStop.race_id == race.id)
            .order_by(PitStop.lap, PitStop.stop_number)
        )
        .scalars()
        .all()
    )

    durations = [s.duration_ms for s in stops if s.duration_ms is not None]
    benchmark_ms = min(durations) if durations else None

    results = db.execute(select(RaceResult).where(RaceResult.race_id == race.id)).scalars().all()
    driver_constructor = {r.driver_id: r.constructor for r in results}

    return {
        "raceId": race.id,
        "benchmark": _seconds(benchmark_ms) if benchmark_ms is not None else None,
        "pitStops": [
            {
                "stopNumber": s.stop_number,
                "lap": s.lap,
                "duration": _seconds(s.duration_ms) if s.duration_ms is not None else None,
                "timeLost": (
                    _seconds(s.duration_ms - benchmark_ms)
                    if s.duration_ms is not None and benchmark_ms is not None
                    else None
                ),
                "driver": {
                    "id": s.driver.id,
                    "ref": s.driver.ref,
                    "code": s.driver.code,
                    "firstName": s.driver.first_name,
                    "lastName": s.driver.last_name,
                },
                "constructor": (
                    constructor_compact(driver_constructor[s.driver_id])
                    if s.driver_id in driver_constructor
                    else None
                ),
            }
            for s in stops
        ],
    }


@router.get("/seasons/{year}/races/{round}/laps")
def get_laps(year: int, round: int, db: Session = Depends(get_db)):
    race = _race_or_404(db, year, round)

    laps = (
        db.execute(
            select(LapTime)
            .where(LapTime.race_id == race.id)
            .order_by(LapTime.driver_id, LapTime.lap_number)
        )
        .scalars()
        .all()
    )

    results = get_race_results(db, race.id)
    driver_constructor = {r.driver_id: r.constructor for r in results}
    driver_position = {r.driver_id: r.position for r in results}

    by_driver: dict[str, list[LapTime]] = defaultdict(list)
    for lap in laps:
        by_driver[lap.driver_id].append(lap)

    driver_ids = sorted(
        by_driver.keys(),
        key=lambda did: driver_position.get(did) or 999,
    )

    drivers_data = []
    for driver_id in driver_ids:
        driver_laps = by_driver[driver_id]
        driver = driver_laps[0].driver
        constructor = driver_constructor.get(driver_id)

        drivers_data.append(
            {
                "driver": driver_summary(driver),
                "constructor": constructor_compact(constructor) if constructor else {},
                "laps": [
                    {
                        "lapNumber": lap.lap_number,
                        "timeMs": lap.time_millis,
                        "sector1Ms": lap.sector1_ms,
                        "sector2Ms": lap.sector2_ms,
                        "sector3Ms": lap.sector3_ms,
                        "compound": lap.compound,
                        "stint": lap.stint,
                        "tyreLife": lap.tyre_life,
                    }
                    for lap in driver_laps
                ],
            }
        )

    return {
        "raceId": race.id,
        "drivers": drivers_data,
    }


@router.get("/seasons/{year}/races/{round}/positions")
def get_positions(year: int, round: int, db: Session = Depends(get_db)):
    race = _race_or_404(db, year, round)

    results = db.execute(select(RaceResult).where(RaceResult.race_id == race.id)).scalars().all()
    if not results:
        return {"raceId": race.id, "totalLaps": 0, "coveredLaps": 0, "drivers": []}

    race_laps = max((r.laps or 0) for r in results)

    lt = LapTime.__table__

    stored = db.execute(
        select(lt.c.driver_id, lt.c.lap_number, lt.c.position).where(
            lt.c.race_id == race.id, lt.c.position.isnot(None)
        )
    ).all()
    if stored:
        return _positions_response(db, race, results, race_laps, stored)

    cumulative = _cumulative_lap_times(race.id)

    ranked_rows = db.execute(
        select(
            cumulative.c.driver_id,
            cumulative.c.lap_number,
            func.rank()
            .over(partition_by=cumulative.c.lap_number, order_by=cumulative.c.cumulative_ms)
            .label("position"),
        )
    ).all()

    if not ranked_rows:
        return {"raceId": race.id, "totalLaps": 0, "coveredLaps": 0, "drivers": []}

    return _positions_response(db, race, results, race_laps, ranked_rows)


@router.get("/seasons/{year}/races/{round}/gaps")
def get_gaps(year: int, round: int, db: Session = Depends(get_db)):
    """Every driver's gap to the race leader, lap by lap (2018+).

    The position chart says who was ahead; this says by how much, which is where
    a race is actually decided — an undercut opening up, a safety car erasing a
    twenty-second lead, a stint quietly falling apart.

    The leader on a given lap is whoever has the lowest elapsed time at the end
    of it, which is not always the driver classified first: someone a lap down
    has a lower elapsed total at their own lap 40 than the leader does. So gaps
    are only comparable between drivers still on the lead lap, and the payload
    marks the lap each driver's data reaches (`coveredLaps`) rather than
    pretending the line continues.

    Gaps are milliseconds behind the leader, so the leader's own line sits at
    zero and every other line is positive — the chart reads downwards as "time
    lost", which is the way people talk about it.
    """
    race = _race_or_404(db, year, round)

    results = db.execute(select(RaceResult).where(RaceResult.race_id == race.id)).scalars().all()
    if not results:
        return {"raceId": race.id, "totalLaps": 0, "coveredLaps": 0, "drivers": []}

    race_laps = max((r.laps or 0) for r in results)

    cumulative = _cumulative_lap_times(race.id)
    rows = db.execute(
        select(
            cumulative.c.driver_id,
            cumulative.c.lap_number,
            cumulative.c.cumulative_ms,
        ).order_by(cumulative.c.lap_number)
    ).all()

    if not rows:
        return {"raceId": race.id, "totalLaps": 0, "coveredLaps": 0, "drivers": []}

    leader_ms: dict[int, int] = {}
    for _driver_id, lap_number, cumulative_ms in rows:
        current = leader_ms.get(lap_number)
        if current is None or cumulative_ms < current:
            leader_ms[lap_number] = cumulative_ms

    gaps_by_driver: dict[str, list[dict]] = defaultdict(list)
    max_lap = 0
    for driver_id, lap_number, cumulative_ms in rows:
        gaps_by_driver[driver_id].append(
            {"lap": lap_number, "gapMs": int(cumulative_ms - leader_ms[lap_number])}
        )
        max_lap = max(max_lap, lap_number)

    driver_constructor = {r.driver_id: r.constructor for r in results}
    driver_final_pos = {r.driver_id: r.position for r in results}
    drivers = db.execute(select(Driver).where(Driver.id.in_(gaps_by_driver.keys()))).scalars().all()
    driver_map = {d.id: d for d in drivers}

    ordered = sorted(gaps_by_driver, key=lambda did: driver_final_pos.get(did) or 999)

    return {
        "raceId": race.id,
        "totalLaps": max(race_laps, max_lap),
        "coveredLaps": max_lap,
        "drivers": [
            {
                "driver": driver_summary(driver_map[driver_id]),
                "constructor": constructor_compact(c)
                if (c := driver_constructor.get(driver_id))
                else {},
                "gaps": gaps_by_driver[driver_id],
            }
            for driver_id in ordered
            if driver_id in driver_map
        ],
    }


@router.get("/seasons/{year}/races/{round}/conditions")
def get_conditions(year: int, round: int, db: Session = Depends(get_db)):
    """Weather, safety car and red flag periods, and the key race control messages."""
    race = _race_or_404(db, year, round)

    messages = (
        db.execute(
            select(RaceControlMessage)
            .options(selectinload(RaceControlMessage.drivers))
            .where(RaceControlMessage.race_id == race.id)
            .order_by(RaceControlMessage.at)
        )
        .scalars()
        .all()
    )
    if not messages:
        return {
            "raceId": race.id,
            "available": False,
            "periods": [],
            "weather": None,
            "wet": None,
            "messages": [],
        }

    rows = [
        {"at": m.at, "lap": m.lap, "flag": m.flag, "message": m.message, "category": m.category}
        for m in messages
    ]
    max_message_lap = max((m.lap for m in messages if m.lap is not None), default=0)
    max_lap = db.execute(
        select(func.max(LapTime.lap_number)).where(LapTime.race_id == race.id)
    ).scalar_one()
    last_lap = max_lap or max_message_lap

    chequered_at = next((m.at for m in messages if m.flag == "CHEQUERED"), None)
    samples = [
        {
            "at": w.at,
            "lap": w.lap,
            "air_c": w.air_c,
            "track_c": w.track_c,
            "humidity": w.humidity,
            "wind_speed": w.wind_speed,
            "rainfall": w.rainfall,
        }
        for w in db.execute(select(RaceWeather).where(RaceWeather.race_id == race.id))
        .scalars()
        .all()
    ]
    compounds = set(
        db.execute(
            select(LapTime.compound)
            .where(LapTime.race_id == race.id, LapTime.compound.is_not(None))
            .distinct()
        )
        .scalars()
        .all()
    )

    colors = {
        r.driver_id: r.constructor.color
        for r in get_race_results(db, race.id)
        if r.constructor is not None
    }

    key_messages = []
    for m, row in zip(messages, rows, strict=True):
        kind = race_conditions.message_kind(row)
        if kind is None:
            continue
        key_messages.append(
            {
                "lap": m.lap,
                "at": m.at.isoformat(),
                "kind": kind,
                "message": m.message,
                "drivers": [{**driver_summary(d), "color": colors.get(d.id)} for d in m.drivers],
            }
        )

    return {
        "raceId": race.id,
        "available": True,
        "periods": race_conditions.periods(rows, last_lap),
        "weather": race_conditions.weather_summary(samples, chequered_at),
        "wet": race_conditions.is_wet(compounds),
        "messages": key_messages,
    }


@router.get("/seasons/{year}/races/{round}/degradation")
def get_degradation(year: int, round: int, db: Session = Depends(get_db)):
    """How lap time decays with tyre age, per compound (2018+).

    Fast-F1 gives each lap a compound and a `tyre_life`, which is all this
    needs: group the race's green-flag laps by compound and tyre age, take the
    median at each age, and fit a straight line through them for a headline
    "seconds lost per lap of tyre age".

    The filtering matters more than the maths. A pit lap, a safety-car lap or a
    lap stuck behind a backmarker is several seconds off the pace, which is an
    order of magnitude more than the degradation being measured, so anything
    slower than 107% of the race's median lap is dropped — along with lap 1,
    which starts from a standstill. What is left is close enough to
    representative green-flag running to compare compounds against each other.
    The payload reports how many laps survived that filter so the UI can say
    when a compound's line rests on almost nothing.
    """
    race = _race_or_404(db, year, round)

    laps = db.execute(
        select(LapTime.compound, LapTime.tyre_life, LapTime.time_millis).where(
            LapTime.race_id == race.id,
            LapTime.time_millis.isnot(None),
            LapTime.compound.isnot(None),
            LapTime.tyre_life.isnot(None),
            LapTime.lap_number > 1,
        )
    ).all()

    if not laps:
        return {
            "raceId": race.id,
            "compounds": [],
            "totalLaps": 0,
            "cleanLaps": 0,
            "thresholdMs": None,
        }

    median_ms = statistics.median(lap.time_millis for lap in laps)
    threshold = median_ms * CLEAN_LAP_THRESHOLD
    clean = [lap for lap in laps if lap.time_millis <= threshold]

    by_compound: dict[str, list] = defaultdict(list)
    for lap in clean:
        by_compound[lap.compound.upper()].append(lap)

    compounds = []
    for compound, compound_laps in by_compound.items():
        by_age: dict[int, list[int]] = defaultdict(list)
        for lap in compound_laps:
            by_age[lap.tyre_life].append(lap.time_millis)

        points = [
            {
                "tyreLife": age,
                "medianMs": int(statistics.median(times)),
                "sampleSize": len(times),
            }
            for age, times in sorted(by_age.items())
        ]

        compounds.append(
            {
                "compound": compound,
                "laps": len(compound_laps),
                "degradationMsPerLap": _slope(
                    [(lap.tyre_life, lap.time_millis) for lap in compound_laps]
                ),
                "points": points,
            }
        )

    compounds.sort(key=lambda c: -c["laps"])

    return {
        "raceId": race.id,
        "compounds": compounds,
        "totalLaps": len(laps),
        "cleanLaps": len(clean),
        "thresholdMs": int(threshold),
    }


def _slope(points: list[tuple[int, int]]) -> float | None:
    """Least-squares gradient in ms per lap of tyre age, or None if undefined.

    Undefined covers the two cases a fit cannot say anything about: fewer than
    two laps, and every lap at the same tyre age (one long stint sampled once),
    where the line would be vertical.
    """
    if len(points) < 2:
        return None

    n = len(points)
    mean_x = sum(x for x, _ in points) / n
    mean_y = sum(y for _, y in points) / n
    variance = sum((x - mean_x) ** 2 for x, _ in points)
    if variance == 0:
        return None

    covariance = sum((x - mean_x) * (y - mean_y) for x, y in points)
    return round(covariance / variance, 1)


@router.get("/seasons/{year}/races/{round}/pitstops/analysis")
def get_pitstops_analysis(year: int, round: int, db: Session = Depends(get_db)):
    """Pit stop analysis for one race.

    f1db measures a stop as *pit lane* time — the run from the pit entry line to
    the exit line, stationary time included. That total is dominated by how long
    the pit lane is (roughly 13s at Melbourne, 24s at Bahrain), so on its own it
    says little about the crew. What isolates the crew and the traffic is the
    gap to the quickest stop of the same race: the transit is common to
    everyone, so whatever is left over is time genuinely lost. Both are
    reported, and the distribution buckets the gap rather than the total.
    """
    race = _race_or_404(db, year, round)

    stops = (
        db.execute(select(PitStop).where(PitStop.race_id == race.id).order_by(PitStop.duration_ms))
        .scalars()
        .all()
    )

    empty = {
        "raceId": race.id,
        "totalStops": len(stops),
        "benchmark": None,
        "avgDuration": None,
        "medianDuration": None,
        "avgTimeLost": None,
        "fastestStop": None,
        "teamAverages": [],
        "distribution": [],
    }
    if not stops:
        return empty

    results = db.execute(select(RaceResult).where(RaceResult.race_id == race.id)).scalars().all()
    driver_constructor = {r.driver_id: r.constructor for r in results}

    valid_stops = [s for s in stops if s.duration_ms is not None]
    if not valid_stops:
        return empty

    fastest = valid_stops[0]
    fastest_constructor = driver_constructor.get(fastest.driver_id)
    benchmark_ms = fastest.duration_ms

    durations = [s.duration_ms for s in valid_stops]
    avg_duration = sum(durations) / len(durations)
    median_duration = statistics.median(durations)

    team_totals: dict[str, dict] = {}
    for s in valid_stops:
        constructor = driver_constructor.get(s.driver_id)
        if not constructor:
            continue
        entry = team_totals.setdefault(
            constructor.id,
            {"constructor": constructor, "total_ms": 0, "best_ms": s.duration_ms, "count": 0},
        )
        entry["total_ms"] += s.duration_ms
        entry["best_ms"] = min(entry["best_ms"], s.duration_ms)
        entry["count"] += 1

    team_averages = sorted(
        [
            {
                "constructor": {
                    "ref": t["constructor"].ref,
                    "name": t["constructor"].name,
                    "color": t["constructor"].color,
                },
                "avgDuration": _seconds(t["total_ms"] / t["count"]),
                "bestDuration": _seconds(t["best_ms"]),
                "avgTimeLost": _seconds(t["total_ms"] / t["count"] - benchmark_ms),
                "stopCount": t["count"],
            }
            for t in team_totals.values()
        ],
        key=lambda x: float(x["avgTimeLost"]),
    )

    buckets = (
        ("+0.0-0.5s", 0, 500),
        ("+0.5-1.0s", 500, 1000),
        ("+1.0-2.0s", 1000, 2000),
        ("+2.0-5.0s", 2000, 5000),
        ("+5.0s or more", 5000, float("inf")),
    )
    distribution = [
        {
            "range": label,
            "count": sum(1 for s in valid_stops if low <= s.duration_ms - benchmark_ms < high),
        }
        for label, low, high in buckets
    ]

    return {
        "raceId": race.id,
        "totalStops": len(stops),
        "benchmark": _seconds(benchmark_ms),
        "avgDuration": _seconds(avg_duration),
        "medianDuration": _seconds(median_duration),
        "avgTimeLost": _seconds(avg_duration - benchmark_ms),
        "fastestStop": {
            "driver": {
                "ref": fastest.driver.ref,
                "code": fastest.driver.code,
                "firstName": fastest.driver.first_name,
                "lastName": fastest.driver.last_name,
            },
            "constructor": {
                "ref": fastest_constructor.ref,
                "name": fastest_constructor.name,
                "color": fastest_constructor.color,
            }
            if fastest_constructor
            else None,
            "lap": fastest.lap,
            "duration": _seconds(benchmark_ms),
            "stopNumber": fastest.stop_number,
        },
        "teamAverages": team_averages,
        "distribution": distribution,
    }


def _positions_response(db: Session, race, results, race_laps: int, rows) -> dict:
    """Shape `(driver_id, lap_number, position)` rows into the positions payload.

    Shared by both sources — Fast-F1's stored positions and the reconstruction
    from lap times — so the two cannot drift in what they return.
    """
    driver_grid = {r.driver_id: r.grid for r in results}
    driver_constructor = {r.driver_id: r.constructor for r in results}
    driver_final_pos = {r.driver_id: r.position for r in results}

    positions_by_driver: dict[str, dict[int, int]] = defaultdict(dict)
    max_lap = 0
    driver_ids_seen: set[str] = set()
    for driver_id, lap_number, position in rows:
        positions_by_driver[driver_id][lap_number] = position
        driver_ids_seen.add(driver_id)
        max_lap = max(max_lap, lap_number)

    if not driver_ids_seen:
        return {"raceId": race.id, "totalLaps": 0, "coveredLaps": 0, "drivers": []}

    for driver_id in driver_ids_seen:
        grid = driver_grid.get(driver_id)
        if grid:
            positions_by_driver[driver_id][0] = grid

    drivers = db.execute(select(Driver).where(Driver.id.in_(driver_ids_seen))).scalars().all()
    driver_map = {d.id: d for d in drivers}

    sorted_driver_ids = sorted(driver_ids_seen, key=lambda d: driver_final_pos.get(d) or 999)

    drivers_data = []
    for driver_id in sorted_driver_ids:
        driver = driver_map.get(driver_id)
        if not driver:
            continue
        constructor = driver_constructor.get(driver_id)
        positions = positions_by_driver.get(driver_id, {})
        drivers_data.append(
            {
                "driver": driver_summary(driver),
                "constructor": constructor_compact(constructor) if constructor else {},
                "positions": [
                    {"lap": lap_num, "position": pos} for lap_num, pos in sorted(positions.items())
                ],
            }
        )

    return {
        "raceId": race.id,
        "totalLaps": max(race_laps, max_lap),
        "coveredLaps": max_lap,
        "drivers": drivers_data,
    }

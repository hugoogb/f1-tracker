from typing import Any, Literal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from src.db.models import QualifyingResult, Race, RaceResult
from src.db.queries import started_race


def _mean(total: float | None, count: int) -> float | None:
    return round(float(total or 0) / count, 2) if count else None


def _positions_by_season(db: Session, model: Any, column: Any, entity_id: str) -> dict[int, Any]:
    rows = db.execute(
        select(
            Race.season_year,
            func.sum(model.position).label("total"),
            func.count(model.position).label("count"),
        )
        .join(Race, model.race_id == Race.id)
        .where(column == entity_id, model.position.isnot(None))
        .group_by(Race.season_year)
    ).all()
    return {row.season_year: row for row in rows}


def pace_by_season(
    db: Session, entity: Literal["driver", "constructor"], entity_id: str
) -> dict[str, Any]:
    def owner(model: Any) -> Any:
        return model.driver_id if entity == "driver" else model.constructor_id

    quali = _positions_by_season(db, QualifyingResult, owner(QualifyingResult), entity_id)
    race = _positions_by_season(db, RaceResult, owner(RaceResult), entity_id)
    starts = db.execute(
        select(func.count()).where(owner(RaceResult) == entity_id, started_race())
    ).scalar()

    def averages(quali_rows: list[Any], race_rows: list[Any]) -> dict[str, Any]:
        quali_count = sum(r.count for r in quali_rows)
        race_count = sum(r.count for r in race_rows)
        return {
            "avgQualiPosition": _mean(sum(r.total for r in quali_rows), quali_count),
            "avgRacePosition": _mean(sum(r.total for r in race_rows), race_count),
            "qualiCount": quali_count,
            "raceCount": race_count,
        }

    seasons = []
    for year in sorted(quali.keys() | race.keys()):
        season = averages(
            [quali[year]] if year in quali else [], [race[year]] if year in race else []
        )
        both = season["avgQualiPosition"] is not None and season["avgRacePosition"] is not None
        seasons.append(
            {
                "year": year,
                **season,
                "delta": round(season["avgRacePosition"] - season["avgQualiPosition"], 2)
                if both
                else None,
            }
        )

    return {
        "seasons": seasons,
        "overall": {
            **averages(list(quali.values()), list(race.values())),
            "starts": starts or 0,
        },
    }

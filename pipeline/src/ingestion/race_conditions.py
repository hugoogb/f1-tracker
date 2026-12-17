"""Store race control messages and weather (2023+ only).

Both come from OpenF1 (`openf1_ingest.py`) through `write_race_conditions`,
the one writer. A race is rewritten whole, so a re-run never duplicates rows.
"""

from sqlalchemy import delete, insert, select
from sqlalchemy.orm import Session

from src.db.models import (
    RaceControlMessage,
    RaceWeather,
    new_uuid,
    race_control_message_drivers,
)

FIRST_CONDITIONS_YEAR = 2023


def races_with_race_control(db: Session) -> set[str]:
    """Ids of races that already have race control messages stored."""
    return set(
        db.execute(select(RaceControlMessage.race_id).group_by(RaceControlMessage.race_id))
        .scalars()
        .all()
    )


def write_race_conditions(
    db: Session,
    race_id: str,
    data: dict,
    abbr_to_id: dict[str, str],
) -> int:
    """Replace a race's messages and weather with `data`. The caller commits.

    Drivers a message names are linked when their abbreviation is among this
    race's entrants; any other is dropped and the message is kept. Returns the
    number of message and weather rows written.
    """
    message_ids = select(RaceControlMessage.id).where(RaceControlMessage.race_id == race_id)
    db.execute(
        delete(race_control_message_drivers).where(
            race_control_message_drivers.c.message_id.in_(message_ids)
        )
    )
    db.execute(delete(RaceControlMessage).where(RaceControlMessage.race_id == race_id))
    db.execute(delete(RaceWeather).where(RaceWeather.race_id == race_id))

    written = 0
    for row in data.get("messages", []):
        message_id = new_uuid()
        db.add(
            RaceControlMessage(
                id=message_id,
                race_id=race_id,
                at=row["at"],
                lap=row.get("lap"),
                category=row["category"],
                flag=row.get("flag"),
                scope=row.get("scope"),
                sector=row.get("sector"),
                message=row["message"],
            )
        )
        driver_ids = {abbr_to_id[code] for code in row.get("drivers", []) if code in abbr_to_id}
        db.flush()
        if driver_ids:
            db.execute(
                insert(race_control_message_drivers),
                [{"message_id": message_id, "driver_id": d} for d in sorted(driver_ids)],
            )
        written += 1

    for row in data.get("weather", []):
        db.add(
            RaceWeather(
                race_id=race_id,
                at=row["at"],
                lap=row.get("lap"),
                air_c=row.get("air_c"),
                track_c=row.get("track_c"),
                humidity=row.get("humidity"),
                pressure=row.get("pressure"),
                wind_speed=row.get("wind_speed"),
                wind_direction=row.get("wind_direction"),
                rainfall=bool(row.get("rainfall")),
            )
        )
        written += 1

    db.flush()
    return written

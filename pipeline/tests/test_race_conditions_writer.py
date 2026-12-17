import datetime

from sqlalchemy import func, select

from src.db.models import RaceControlMessage, RaceWeather, race_control_message_drivers
from src.ingestion.race_conditions import races_with_race_control, write_race_conditions

T0 = datetime.datetime(2023, 3, 5, 15, 0, tzinfo=datetime.UTC)
ABBR = {"VER": "driver-1", "PER": "driver-2"}


def _data():
    return {
        "messages": [
            {
                "at": T0,
                "lap": 1,
                "category": "Flag",
                "flag": "GREEN",
                "scope": "Track",
                "sector": None,
                "message": "GREEN LIGHT - PIT EXIT OPEN",
                "drivers": [],
            },
            {
                "at": T0 + datetime.timedelta(minutes=5),
                "lap": 4,
                "category": "Other",
                "flag": None,
                "scope": "Driver",
                "sector": None,
                "message": "FIA STEWARDS: CAR 2 (PER) AND CAR 3 (LAW) NOTED",
                "drivers": ["PER", "LAW"],
            },
        ],
        "weather": [
            {
                "at": T0 + datetime.timedelta(minutes=i),
                "lap": i,
                "air_c": 24.5,
                "track_c": 31.0,
                "humidity": 40.0,
                "pressure": 1011.2,
                "wind_speed": 2.1,
                "wind_direction": 180,
                "rainfall": False,
            }
            for i in range(3)
        ],
    }


def test_writes_messages_weather_and_links(db, race_seed_data):
    written = write_race_conditions(db, "race-1", _data(), ABBR)
    db.commit()

    assert written == 5
    assert db.query(RaceControlMessage).count() == 2
    assert db.query(RaceWeather).count() == 3
    links = db.execute(select(race_control_message_drivers)).all()
    assert [link.driver_id for link in links] == ["driver-2"]


def test_rewrite_replaces_rows(db, race_seed_data):
    write_race_conditions(db, "race-1", _data(), ABBR)
    db.commit()
    write_race_conditions(db, "race-1", _data(), ABBR)
    db.commit()

    assert db.query(RaceControlMessage).count() == 2
    assert db.query(RaceWeather).count() == 3
    assert db.execute(select(func.count()).select_from(race_control_message_drivers)).scalar() == 1


def test_races_with_race_control(db, race_seed_data):
    assert races_with_race_control(db) == set()

    write_race_conditions(db, "race-1", _data(), ABBR)
    db.commit()

    assert races_with_race_control(db) == {"race-1"}

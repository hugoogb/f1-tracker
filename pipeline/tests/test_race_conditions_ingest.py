import datetime

from src.db.models import Race, RaceControlMessage, RaceWeather
from src.ingestion import openf1_ingest
from src.ingestion.lap_targets import KIND_CONDITIONS, find_targets
from src.ingestion.openf1_ingest import OpenF1ConditionsIngestor

T0 = datetime.datetime(2023, 3, 5, 15, 0, tzinfo=datetime.UTC)


def _race(race_id, year, rnd, date):
    return Race(
        id=race_id,
        season_year=year,
        round=rnd,
        name=f"{year} R{rnd}",
        circuit_id="circuit-1",
        date=date,
    )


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
            }
        ],
        "weather": [
            {
                "at": T0,
                "lap": 1,
                "air_c": 24.5,
                "track_c": 31.0,
                "humidity": 40.0,
                "pressure": 1011.2,
                "wind_speed": 2.1,
                "wind_direction": 180,
                "rainfall": False,
            }
        ],
    }


def test_conditions_target_only_from_2023(db, seed_data):
    db.add_all(
        [
            _race("r22", 2022, 1, datetime.date(2022, 3, 20)),
            _race("r23", 2023, 1, datetime.date(2023, 3, 5)),
        ]
    )
    db.commit()

    targets = find_targets(db, {KIND_CONDITIONS})

    assert [(t["year"], t["round"], t["need"]) for t in targets] == [(2023, 1, ["conditions"])]


def test_conditions_target_skips_stored_and_future(db, seed_data):
    tomorrow = datetime.date.today() + datetime.timedelta(days=1)
    db.add_all(
        [
            _race("r23", 2023, 1, datetime.date(2023, 3, 5)),
            _race("future", tomorrow.year, 1, tomorrow),
        ]
    )
    db.add(
        RaceControlMessage(id="m1", race_id="r23", at=T0, category="Flag", message="GREEN LIGHT")
    )
    db.commit()

    assert find_targets(db, {KIND_CONDITIONS}) == []


def test_ingestor_writes_and_commits(db, race_seed_data, monkeypatch):
    monkeypatch.setattr(
        openf1_ingest, "fetch_race_conditions", lambda client, year, race_date: (["VER"], _data())
    )

    OpenF1ConditionsIngestor(db, client=object()).ingest()

    assert db.query(RaceControlMessage).count() == 1
    assert db.query(RaceWeather).count() == 1
    assert find_targets(db, {KIND_CONDITIONS}) == []


def test_ingestor_leaves_unpublished_outstanding(db, race_seed_data, monkeypatch):
    monkeypatch.setattr(
        openf1_ingest, "fetch_race_conditions", lambda client, year, race_date: ([], {})
    )

    OpenF1ConditionsIngestor(db, client=object()).ingest()

    assert db.query(RaceControlMessage).count() == 0
    assert len(find_targets(db, {KIND_CONDITIONS})) == 1

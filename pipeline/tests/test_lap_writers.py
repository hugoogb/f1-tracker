"""What lands in the database, and what is still outstanding.

The OpenF1 ingest turns sessions into rows keyed by driver abbreviation; these
cover the half that does not care where the rows came from: matching codes to
this race's entrants, the two writers, and `find_targets()`, the one definition
of what is missing that the ingest, `/api/ops/status` and the Monday report share.
"""

import datetime

from src.db.models import LapTime, QualifyingResult, Race, Season
from src.ingestion.base import build_abbr_to_driver_id, race_entrant_codes
from src.ingestion.lap_targets import KIND_LAPS, KIND_QUALI_SECTORS, find_targets
from src.ingestion.lap_times import write_lap_rows
from src.ingestion.qualifying_sectors import write_quali_sectors

VER_LAP = {
    "driver": "VER",
    "lap_number": 1,
    "time_millis": 92500,
    "sector1_ms": 30000,
    "sector2_ms": 31500,
    "sector3_ms": 31000,
    "compound": "SOFT",
    "stint": 1,
    "tyre_life": 3,
}


def _abbr_map(db, race_id="race-1"):
    return build_abbr_to_driver_id(["VER", "PER"], race_entrant_codes(db, race_id))


def test_race_entrant_codes_scopes_to_the_race(db, race_seed_data):
    codes = race_entrant_codes(db, "race-1")

    assert codes == {"VER": "driver-1", "PER": "driver-2"}


def test_build_abbr_to_driver_id_drops_codes_from_other_eras(db, race_seed_data):
    mapping = build_abbr_to_driver_id(["VER", "HUL"], race_entrant_codes(db, "race-1"))

    assert mapping == {"VER": "driver-1"}


def test_write_lap_rows_stores_laps(db, race_seed_data):
    rows = [VER_LAP, {"driver": "PER", "lap_number": 1, "time_millis": 93250, "compound": "MEDIUM"}]

    written = write_lap_rows(db, "race-1", rows, _abbr_map(db))
    db.commit()

    assert written == 2
    stored = db.query(LapTime).order_by(LapTime.driver_id).all()
    assert len(stored) == 2
    assert stored[0].time_millis == 92500
    assert stored[0].sector2_ms == 31500
    assert stored[1].compound == "MEDIUM"
    assert stored[1].stint is None


def test_write_lap_rows_is_idempotent(db, race_seed_data):
    write_lap_rows(db, "race-1", [VER_LAP], _abbr_map(db))
    db.commit()
    write_lap_rows(db, "race-1", [VER_LAP], _abbr_map(db))
    db.commit()

    assert db.query(LapTime).count() == 1


def test_write_lap_rows_skips_drivers_not_in_this_race(db, race_seed_data):
    rows = [{"driver": "SEN", "lap_number": 1, "time_millis": 92500}]

    written = write_lap_rows(db, "race-1", rows, _abbr_map(db))
    db.commit()

    assert written == 0
    assert db.query(LapTime).count() == 0


def test_write_quali_sectors_fills_existing_rows(db, race_seed_data):
    bests = {
        "VER": {
            "Q1": {"s1_ms": 30000, "s2_ms": 31000, "s3_ms": 30000, "lap_ms": 91000},
            "Q3": {"s1_ms": 29000, "s2_ms": 30500, "s3_ms": 30000, "lap_ms": 89500},
        },
        "SEN": {"Q1": {"s1_ms": 1, "s2_ms": 1, "s3_ms": 1, "lap_ms": 3}},
    }

    updated = write_quali_sectors(db, "race-1", bests, _abbr_map(db))
    db.commit()

    assert updated == 1
    quali = db.query(QualifyingResult).filter_by(driver_id="driver-1").one()
    assert quali.q1_s1_ms == 30000
    assert quali.q3_s1_ms == 29000
    assert quali.q2_s1_ms is None
    assert quali.q3 == "1:29.708"
    other = db.query(QualifyingResult).filter_by(driver_id="driver-2").one()
    assert other.q1_s1_ms is None


def test_write_quali_sectors_without_qualifying_rows_is_a_no_op(db, race_seed_data):
    db.query(QualifyingResult).delete()
    db.commit()

    assert write_quali_sectors(db, "race-1", {"VER": {"Q1": {"lap_ms": 1}}}, _abbr_map(db)) == 0


def test_find_targets_lists_races_missing_both_kinds(db, race_seed_data):
    targets = find_targets(db, need={KIND_LAPS, KIND_QUALI_SECTORS})

    assert len(targets) == 1
    assert targets[0]["race_id"] == "race-1"
    assert targets[0]["year"] == 2023
    assert targets[0]["need"] == [KIND_LAPS, KIND_QUALI_SECTORS]


def test_find_targets_drops_what_is_already_loaded(db, race_seed_data):
    write_lap_rows(db, "race-1", [VER_LAP], _abbr_map(db))
    db.commit()

    targets = find_targets(db, need={KIND_LAPS, KIND_QUALI_SECTORS})

    assert targets[0]["need"] == [KIND_QUALI_SECTORS]

    write_quali_sectors(
        db,
        "race-1",
        {"VER": {"Q1": {"s1_ms": 1, "s2_ms": 2, "s3_ms": 3, "lap_ms": 6}}},
        _abbr_map(db),
    )
    db.commit()

    assert find_targets(db, need={KIND_LAPS, KIND_QUALI_SECTORS}) == []


def test_find_targets_ignores_races_that_have_not_happened(db, race_seed_data):
    db.add(
        Race(
            id="race-2",
            season_year=2023,
            round=2,
            name="Future Grand Prix",
            circuit_id="circuit-1",
            date=datetime.date.today() + datetime.timedelta(days=7),
        )
    )
    db.commit()

    assert [t["race_id"] for t in find_targets(db, need={KIND_LAPS})] == ["race-1"]


def test_find_targets_ignores_seasons_before_lap_data(db, race_seed_data):
    db.add(Season(year=2010))
    db.add(
        Race(
            id="race-old",
            season_year=2010,
            round=1,
            name="Old Grand Prix",
            circuit_id="circuit-1",
            date=datetime.date(2010, 3, 14),
        )
    )
    db.commit()

    assert [t["race_id"] for t in find_targets(db, need={KIND_LAPS})] == ["race-1"]


def test_find_targets_honours_the_limit_and_order(db, race_seed_data):
    db.add(
        Race(
            id="race-2",
            season_year=2023,
            round=2,
            name="Second Grand Prix",
            circuit_id="circuit-1",
            date=datetime.date(2023, 3, 19),
        )
    )
    db.commit()

    newest = find_targets(db, need={KIND_LAPS}, limit=1)
    oldest = find_targets(db, need={KIND_LAPS}, limit=1, oldest_first=True)

    assert [t["race_id"] for t in newest] == ["race-2"]
    assert [t["race_id"] for t in oldest] == ["race-1"]

"""Tests for RaceIngestor schedule reconciliation.

Regression coverage for the 2026 Bahrain/Saudi cancellation: when a race is
cancelled mid-season, the canonical schedule drops it and renumbers the
remaining rounds. The ingestor must reconcile the stored schedule (remove
cancelled races, fix renumbered rounds) instead of freezing it after the first
seed, otherwise results get attached to the wrong race.
"""

from datetime import UTC, date, datetime
from unittest.mock import patch

import pytest
from sqlalchemy import func, select, text

from src.db.models import (
    Circuit,
    Constructor,
    Driver,
    Race,
    RaceControlMessage,
    RaceResult,
    RaceWeather,
    Season,
    race_control_message_drivers,
)
from src.ingestion.f1db import F1DBData
from src.ingestion.races import RaceIngestor


def _f1db(rows: list[tuple[int, int, str, str]]) -> F1DBData:
    """Build an f1db-shaped dataset from (year, round, circuit, date) rows."""
    return F1DBData(
        {
            "countries": [],
            "grandsPrix": [
                {"id": circuit, "name": circuit.title(), "fullName": f"{circuit.title()} GP"}
                for _, _, circuit, _ in rows
            ],
            "races": [
                {
                    "id": f"{year}{rnd}",
                    "year": year,
                    "round": rnd,
                    "grandPrixId": circuit,
                    "circuitId": circuit,
                    "circuitLayoutId": f"{circuit}-1",
                    "date": race_date,
                    "time": "15:00",
                }
                for year, rnd, circuit, race_date in rows
            ],
        }
    )


def _ingest(db, data: F1DBData, year_range):
    """Run RaceIngestor against a stubbed f1db dataset."""
    with patch("src.ingestion.races.f1db.load", return_value=data):
        RaceIngestor(db).ingest(year_range=year_range)


@pytest.fixture()
def circuits(db):
    refs = [
        "albert_park",
        "shanghai",
        "suzuka",
        "bahrain",
        "jeddah",
        "miami",
        "villeneuve",
        "monaco",
    ]
    for ref in refs:
        db.add(Circuit(id=ref, ref=ref, name=ref.title(), country="X"))
    db.add(Driver(id="drv", ref="drv", first_name="A", last_name="B"))
    db.add(Constructor(id="con", ref="con", name="C"))
    db.add(Season(year=2026))
    db.commit()


def _add_race(db, year, rnd, circuit, race_date, with_result=False):
    rid = f"{year}_{rnd:02d}"
    db.add(
        Race(
            id=rid,
            season_year=year,
            round=rnd,
            name=f"{circuit} GP",
            circuit_id=circuit,
            date=race_date,
        )
    )
    if with_result:
        db.add(
            RaceResult(
                id=f"{rid}_R_drv",
                race_id=rid,
                driver_id="drv",
                constructor_id="con",
                position=1,
                points=25.0,
            )
        )
    db.commit()


def test_cancelled_races_are_removed_and_rounds_realigned(db, circuits):
    """Stale schedule with cancelled Bahrain/Saudi gets reconciled to canonical."""
    _add_race(db, 2026, 1, "albert_park", date(2026, 3, 8))
    _add_race(db, 2026, 2, "shanghai", date(2026, 3, 15))
    _add_race(db, 2026, 3, "suzuka", date(2026, 3, 29))
    _add_race(db, 2026, 4, "bahrain", date(2026, 4, 12), with_result=True)
    _add_race(db, 2026, 5, "jeddah", date(2026, 4, 19), with_result=True)
    _add_race(db, 2026, 6, "miami", date(2026, 5, 3))

    canonical = _f1db(
        [
            (2026, 1, "albert_park", "2026-03-08"),
            (2026, 2, "shanghai", "2026-03-15"),
            (2026, 3, "suzuka", "2026-03-29"),
            (2026, 4, "miami", "2026-05-03"),
        ]
    )

    _ingest(db, canonical, (2026, 2026))

    races = db.query(Race).filter(Race.season_year == 2026).order_by(Race.round).all()
    round_to_circuit = {r.round: r.circuit_id for r in races}

    assert len(races) == 4
    assert round_to_circuit == {
        1: "albert_park",
        2: "shanghai",
        3: "suzuka",
        4: "miami",
    }
    assert not db.query(Race).filter(Race.circuit_id.in_(["bahrain", "jeddah"])).all()

    assert db.query(RaceResult).count() == 0


def test_schedule_extension_does_not_purge(db, circuits):
    """Appending a newly-added round must NOT wipe existing races/results."""
    _add_race(db, 2026, 1, "albert_park", date(2026, 3, 8), with_result=True)
    _add_race(db, 2026, 2, "shanghai", date(2026, 3, 15))

    canonical = _f1db(
        [
            (2026, 1, "albert_park", "2026-03-08"),
            (2026, 2, "shanghai", "2026-03-15"),
            (2026, 3, "suzuka", "2026-03-29"),
        ]
    )

    _ingest(db, canonical, (2026, 2026))

    races = db.query(Race).filter(Race.season_year == 2026).order_by(Race.round).all()
    assert len(races) == 3
    assert db.query(RaceResult).count() == 1


def test_unknown_season_is_skipped(db, circuits):
    """Races for a season that isn't in the DB are ignored, not inserted."""
    canonical = _f1db(
        [
            (2026, 1, "albert_park", "2026-03-08"),
            (1999, 1, "monaco", "1999-05-16"),
        ]
    )

    _ingest(db, canonical, None)

    assert db.query(Race).filter(Race.season_year == 1999).count() == 0
    assert db.query(Race).filter(Race.season_year == 2026).count() == 1


def test_race_names_come_from_grand_prix(db, circuits):
    """Race name is the grand prix full name, not the circuit id."""
    _ingest(db, _f1db([(2026, 1, "albert_park", "2026-03-08")]), (2026, 2026))

    race = db.query(Race).filter(Race.season_year == 2026).one()
    assert race.name == "Albert_Park GP"
    assert race.date == date(2026, 3, 8)


def test_title_decider_flags_come_from_f1db(db, circuits):
    """The race f1db marks as settling each title carries the flag; the rest do not."""
    data = _f1db([(2026, 1, "albert_park", "2026-03-08"), (2026, 2, "shanghai", "2026-03-15")])
    data.races[1]["driversChampionshipDecider"] = True
    data.races[0]["constructorsChampionshipDecider"] = True
    _ingest(db, data, (2026, 2026))

    flags = {
        r.round: (r.drivers_title_decider, r.constructors_title_decider)
        for r in db.query(Race).filter(Race.season_year == 2026)
    }
    assert flags == {1: (False, True), 2: (True, False)}


def test_a_renamed_circuit_does_not_purge_the_season(db, circuits):
    """f1db renaming a circuit (sochi -> sirius) repoints the round; results survive."""
    db.add(Circuit(id="sirius", ref="sirius", name="Sirius", country="X"))
    db.add(Circuit(id="sochi", ref="sochi", name="Sochi", country="X"))
    db.commit()
    _add_race(db, 2026, 1, "albert_park", date(2026, 3, 8), with_result=True)
    _add_race(db, 2026, 2, "sochi", date(2026, 3, 15), with_result=True)

    data = _f1db([(2026, 1, "albert_park", "2026-03-08"), (2026, 2, "sirius", "2026-03-15")])
    data.circuits = [{"id": "albert_park"}, {"id": "sirius"}]
    _ingest(db, data, (2026, 2026))

    assert db.get(Race, "2026_02").circuit_id == "sirius"
    assert db.query(RaceResult).count() == 2


def test_a_round_moved_to_another_known_circuit_still_purges(db, circuits):
    _add_race(db, 2026, 1, "albert_park", date(2026, 3, 8), with_result=True)

    data = _f1db([(2026, 1, "shanghai", "2026-03-15")])
    data.circuits = [{"id": "albert_park"}, {"id": "shanghai"}]
    _ingest(db, data, (2026, 2026))

    assert db.get(Race, "2026_01").circuit_id == "shanghai"
    assert db.query(RaceResult).count() == 0


def test_a_purge_removes_race_conditions_with_their_links(db, circuits):
    _add_race(db, 2026, 1, "albert_park", date(2026, 3, 8), with_result=True)
    at = datetime(2026, 3, 8, 5, 0, tzinfo=UTC)
    db.add(
        RaceControlMessage(
            id="m1", race_id="2026_01", at=at, category="SafetyCar", message="SAFETY CAR DEPLOYED"
        )
    )
    db.add(RaceWeather(id="w1", race_id="2026_01", at=at, air_c=20.0))
    db.flush()
    db.execute(race_control_message_drivers.insert().values(message_id="m1", driver_id="drv"))
    db.commit()

    db.execute(text("PRAGMA foreign_keys=ON"))
    try:
        data = _f1db([(2026, 1, "shanghai", "2026-03-15")])
        data.circuits = [{"id": "albert_park"}, {"id": "shanghai"}]
        _ingest(db, data, (2026, 2026))
    finally:
        db.execute(text("PRAGMA foreign_keys=OFF"))

    assert db.query(RaceControlMessage).count() == 0
    assert db.query(RaceWeather).count() == 0
    assert db.scalar(select(func.count()).select_from(race_control_message_drivers)) == 0
    assert db.get(Race, "2026_01").circuit_id == "shanghai"

"""Race conditions derivation and its endpoint."""

import datetime
import json
from pathlib import Path

from src.api.race_conditions import is_wet, message_kind, periods, weather_summary
from src.db.models import Driver, LapTime, Race, RaceControlMessage, RaceWeather, Season
from src.ingestion.openf1 import race_control_rows

FIXTURE = Path(__file__).parent / "fixtures" / "openf1" / "race_control_9636.json"
T0 = datetime.datetime(2024, 11, 3, 17, 0, tzinfo=datetime.UTC)


def at(minutes):
    return T0 + datetime.timedelta(minutes=minutes)


def test_periods_sao_paulo_2024():
    rows = race_control_rows(json.loads(FIXTURE.read_text()), {})
    assert periods(rows, 69) == [
        {"kind": "vsc", "startLap": 28, "endLap": 28},
        {"kind": "sc", "startLap": 30, "endLap": 31},
        {"kind": "red", "startLap": 32, "endLap": 32},
        {"kind": "sc", "startLap": 39, "endLap": 42},
    ]


def test_periods_sc_open_at_flag():
    messages = [{"at": at(0), "lap": 55, "flag": None, "message": "SAFETY CAR DEPLOYED"}]
    assert periods(messages, 57) == [{"kind": "sc", "startLap": 55, "endLap": 57}]


def test_periods_vsc_upgraded_to_sc():
    messages = [
        {"at": at(0), "lap": 10, "flag": None, "message": "VIRTUAL SAFETY CAR DEPLOYED"},
        {"at": at(1), "lap": 12, "flag": None, "message": "SAFETY CAR DEPLOYED"},
        {"at": at(2), "lap": 14, "flag": None, "message": "SAFETY CAR IN THIS LAP"},
    ]
    assert periods(messages, 50) == [
        {"kind": "vsc", "startLap": 10, "endLap": 11},
        {"kind": "sc", "startLap": 12, "endLap": 14},
    ]


def test_penalty_needs_the_stewards():
    assert message_kind({"message": "CAR 81 (PIA) PENALTY SERVED", "category": "Other"}) is None
    assert (
        message_kind({"message": "FIA STEWARDS: 5 SECOND TIME PENALTY FOR CAR 1 (VER)"})
        == "penalty"
    )


def test_stewards_served_is_not_a_penalty_and_a_reprimand_is():
    served = {"message": "FIA STEWARDS: 5 SECOND TIME PENALTY SERVED FOR CAR 1 (VER)"}
    assert message_kind(served) is None
    assert message_kind({"message": "FIA STEWARDS: REPRIMAND FOR CAR 1 (VER)"}) == "penalty"


def test_message_kinds_sao_paulo():
    rows = race_control_rows(json.loads(FIXTURE.read_text()), {})
    penalties = [r["message"] for r in rows if message_kind(r) == "penalty"]
    assert penalties == [
        "FIA STEWARDS: 10 SECOND TIME PENALTY FOR CAR 50 (BEA) - CAUSING A COLLISION",
        "FIA STEWARDS: 10 SECOND TIME PENALTY FOR CAR 81 (PIA) - CAUSING A COLLISION",
        "FIA STEWARDS: BLACK FLAG FOR CAR 27 (HUL)",
    ]
    collision = next(
        r for r in rows if r["message"].startswith("TURN 1 INCIDENT INVOLVING CARS 44")
    )
    assert message_kind(collision) == "incident"
    reviewed = next(r for r in rows if "REVIEWED NO FURTHER" in r["message"])
    assert message_kind(reviewed) == "no_action"
    assert message_kind({"message": "BLUE FLAG FOR CAR 1 (VER)", "flag": "BLUE"}) is None
    assert message_kind({"message": "CAR 1 (VER) TRACK LIMITS", "category": "Other"}) is None


def test_weather_summary_window():
    chequered = at(100)
    samples = [
        {"at": at(-10), "lap": None, "air_c": 30.0, "rainfall": True},
        {
            "at": at(1),
            "lap": 1,
            "air_c": 20.0,
            "track_c": 30.0,
            "humidity": 50.0,
            "wind_speed": 1.0,
            "rainfall": False,
        },
        {
            "at": at(2),
            "lap": 2,
            "air_c": 22.0,
            "track_c": 34.0,
            "humidity": 60.0,
            "wind_speed": 3.0,
            "rainfall": False,
        },
        {"at": at(120), "lap": 60, "air_c": 40.0, "rainfall": True},
    ]
    summary = weather_summary(samples, chequered)
    assert summary["rainLaps"] == []
    assert (summary["airMin"], summary["airMax"]) == (20.0, 22.0)
    assert (summary["trackMin"], summary["trackMax"]) == (30.0, 34.0)
    assert summary["humidityAvg"] == 55.0
    assert summary["windMax"] == 3.0
    assert [b["lap"] for b in summary["byLap"]] == [1, 2]
    assert weather_summary([{"at": at(0), "lap": None, "rainfall": False}], None) is None


def test_is_wet():
    assert is_wet(set()) is None
    assert is_wet({"SOFT", "MEDIUM"}) is False
    assert is_wet({"INTERMEDIATE", "SOFT"}) is True


def test_endpoint_unavailable_before_data(client, race_seed_data, db):
    db.add(Season(year=2022))
    db.add(Race(id="race-2022", season_year=2022, round=1, name="Old", circuit_id="circuit-1"))
    db.commit()
    body = client.get("/api/seasons/2022/races/1/conditions").json()
    assert body["available"] is False
    assert body["wet"] is None
    assert body["messages"] == []


def test_endpoint_available(client, race_seed_data, db):
    ver = db.get(Driver, "driver-1")
    m1 = RaceControlMessage(
        race_id="race-1", at=at(10), lap=3, category="SafetyCar", message="SAFETY CAR DEPLOYED"
    )
    m1.drivers.append(ver)
    m2 = RaceControlMessage(
        race_id="race-1", at=at(20), lap=5, category="SafetyCar", message="SAFETY CAR IN THIS LAP"
    )
    m3 = RaceControlMessage(
        race_id="race-1", at=at(21), lap=5, category="Drs", message="DRS ENABLED"
    )
    db.add_all([m1, m2, m3])
    db.add(RaceWeather(race_id="race-1", at=at(11), lap=3, air_c=20.0, track_c=30.0, rainfall=True))
    db.add(LapTime(race_id="race-1", driver_id="driver-1", lap_number=1, compound="SOFT"))
    db.add(LapTime(race_id="race-1", driver_id="driver-1", lap_number=8, compound="INTERMEDIATE"))
    db.commit()

    body = client.get("/api/seasons/2023/races/1/conditions").json()
    assert body["available"] is True
    assert body["periods"] == [{"kind": "sc", "startLap": 3, "endLap": 5}]
    assert body["wet"] is True
    assert body["weather"]["rainLaps"] == [3]
    assert [m["kind"] for m in body["messages"]] == ["safety_car", "safety_car"]
    assert [d["ref"] for d in body["messages"][0]["drivers"]] == ["max_verstappen"]
    assert body["messages"][0]["drivers"][0]["color"] == "#3671C6"
    assert body["messages"][1]["drivers"] == []

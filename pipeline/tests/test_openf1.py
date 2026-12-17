"""OpenF1 transforms, client pacing and the on-box ingestors."""

import datetime
import json
from pathlib import Path

import pytest
import requests

from src.db.models import (
    Constructor,
    Driver,
    LapTime,
    QualifyingResult,
    Race,
    RaceResult,
    Season,
    Status,
)
from src.ingestion import openf1, openf1_ingest

T0 = datetime.datetime(2025, 6, 15, 18, 0, tzinfo=datetime.UTC)


def at(seconds: float) -> str:
    return (T0 + datetime.timedelta(seconds=seconds)).isoformat()


def lap(number, lap_number, start, duration, out_lap=False, s1=30.0, s2=31.0, s3=None):
    return {
        "driver_number": number,
        "lap_number": lap_number,
        "date_start": at(start) if start is not None else None,
        "lap_duration": duration,
        "duration_sector_1": s1,
        "duration_sector_2": s2,
        "duration_sector_3": s3 if s3 is not None else (duration - 61.0 if duration else None),
        "is_pit_out_lap": out_lap,
    }


def stint(number, stint_number, lap_start, compound, age=0):
    return {
        "driver_number": number,
        "stint_number": stint_number,
        "lap_start": lap_start,
        "lap_end": None,
        "compound": compound,
        "tyre_age_at_start": age,
    }


def five_laps(out_lap):
    return [lap(1, n, (n - 1) * 90, 90.0, out_lap=(n == out_lap)) for n in range(1, 6)]


def rows_by_lap(rows):
    return {r["lap_number"]: r for r in rows}


def test_lap_rows_carry_the_writer_shape():
    rows = openf1.race_lap_rows(
        {1: "VER"},
        [lap(1, 1, 0, 90.123), lap(1, 2, 90.123, 91.0)],
        [stint(1, 1, 1, "SOFT", age=3)],
        [{"driver_number": 1, "date": at(10), "position": 2}],
    )
    assert rows_by_lap(rows)[1] == {
        "driver": "VER",
        "lap_number": 1,
        "position": 2,
        "time_millis": 90_123,
        "sector1_ms": 30_000,
        "sector2_ms": 31_000,
        "sector3_ms": 29_123,
        "compound": "SOFT",
        "stint": 1,
        "tyre_life": 4,
    }


def test_a_driver_with_no_acronym_is_left_out():
    assert openf1.race_lap_rows({}, [lap(1, 1, 0, 90.0)], [], []) == []


@pytest.mark.parametrize(
    "lap_start", [3, 2], ids=["stint starts on the out-lap", "stint starts on the in-lap"]
)
def test_a_new_stint_starts_on_the_out_lap(lap_start):
    rows = rows_by_lap(
        openf1.race_lap_rows(
            {1: "VER"},
            five_laps(out_lap=3),
            [stint(1, 1, 1, "MEDIUM"), stint(1, 2, lap_start, "HARD")],
            [],
        )
    )
    assert [rows[n]["compound"] for n in range(1, 6)] == [
        "MEDIUM",
        "MEDIUM",
        "HARD",
        "HARD",
        "HARD",
    ]
    assert [rows[n]["tyre_life"] for n in range(1, 6)] == [1, 2, 1, 2, 3]


def test_a_stint_misplaced_on_lap_two_moves_to_the_real_stop():
    rows = rows_by_lap(
        openf1.race_lap_rows(
            {1: "VER"},
            five_laps(out_lap=4),
            [stint(1, 1, 1, "MEDIUM"), stint(1, 2, 2, "SOFT")],
            [],
        )
    )
    assert [rows[n]["stint"] for n in range(1, 6)] == [1, 1, 1, 2, 2]


def test_back_to_back_pit_passes_each_take_their_own_out_lap():
    laps = [lap(1, n, (n - 1) * 90, 90.0, out_lap=n in (3, 4)) for n in range(1, 6)]
    rows = rows_by_lap(
        openf1.race_lap_rows(
            {1: "VER"},
            laps,
            [stint(1, 1, 1, "HARD"), stint(1, 2, 2, "HARD", 2), stint(1, 3, 3, "HARD", 3)],
            [],
        )
    )
    assert [rows[n]["stint"] for n in range(1, 6)] == [1, 1, 2, 3, 3]
    assert [rows[n]["tyre_life"] for n in range(1, 6)] == [1, 2, 3, 4, 5]


def test_position_is_the_last_one_published_before_the_lap_ended():
    positions = [
        {"driver_number": 1, "date": at(5), "position": 3},
        {"driver_number": 1, "date": at(89), "position": 2},
        {"driver_number": 1, "date": at(150), "position": 1},
    ]
    rows = rows_by_lap(
        openf1.race_lap_rows({1: "VER"}, [lap(1, 1, 0, 90.0), lap(1, 2, 90.0, 90.0)], [], positions)
    )
    assert rows[1]["position"] == 2
    assert rows[2]["position"] == 1


def test_qualifying_laps_are_split_by_the_race_control_phase():
    race_control = [
        {"date": at(0), "qualifying_phase": 1, "message": "SESSION STARTED"},
        {"date": at(600), "qualifying_phase": 1, "message": "SESSION FINISHED"},
        {"date": at(700), "qualifying_phase": None, "message": "FIA STEWARDS: ..."},
        {"date": at(900), "qualifying_phase": 2, "message": "SESSION STARTED"},
    ]
    laps = [
        lap(1, 1, 100, 85.0),
        lap(1, 2, 590, 84.5),
        lap(1, 3, 1000, 84.0, s1=29.0),
        lap(1, 4, 1100, 99.0),
        lap(1, 5, None, 80.0),
    ]
    bests = openf1.qualifying_bests({1: "VER"}, laps, race_control)
    assert bests == {
        "VER": {
            "Q1": {"s1_ms": 30_000, "s2_ms": 31_000, "s3_ms": 23_500, "lap_ms": 84_500},
            "Q2": {"s1_ms": 29_000, "s2_ms": 31_000, "s3_ms": 23_000, "lap_ms": 84_000},
        }
    }


SESSIONS = [
    {
        "session_key": 10,
        "meeting_key": 7,
        "session_name": "Qualifying",
        "date_start": "2026-11-21T04:00:00+00:00",
    },
    {
        "session_key": 11,
        "meeting_key": 7,
        "session_name": "Race",
        "date_start": "2026-11-22T04:00:00+00:00",
    },
    {
        "session_key": 12,
        "meeting_key": 8,
        "session_name": "Race",
        "date_start": "2026-11-29T16:00:00+00:00",
        "is_cancelled": True,
    },
]


def test_sessions_are_found_through_the_race_a_day_either_side():
    race_date = datetime.date(2026, 11, 21)
    assert openf1.find_session(SESSIONS, race_date, "Race")["session_key"] == 11
    assert openf1.find_session(SESSIONS, race_date, "Qualifying")["session_key"] == 10
    assert openf1.find_session(SESSIONS, datetime.date(2026, 11, 29), "Race") is None


class FakeResponse:
    def __init__(self, status, body=None):
        self.status_code = status
        self.body = body

    def json(self):
        return self.body

    def raise_for_status(self):
        if self.status_code >= 400:
            raise requests.HTTPError(str(self.status_code))


class FakeHttp:
    def __init__(self, responses):
        self.headers = {}
        self.responses = list(responses)
        self.calls = []

    def get(self, url, params=None, timeout=None):
        self.calls.append((url, params))
        return self.responses.pop(0)


class FakeClock:
    def __init__(self):
        self.now = 0.0
        self.slept = []

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds

    def __call__(self):
        return self.now


def test_client_paces_requests_and_reads_404_as_no_rows():
    clock = FakeClock()
    http = FakeHttp([FakeResponse(200, [{"a": 1}]), FakeResponse(404, {"detail": "No results"})])
    client = openf1.OpenF1Client(http=http, sleep=clock.sleep, clock=clock)
    assert client.get("laps", session_key=1) == [{"a": 1}]
    assert client.get("laps", session_key=2) == []
    assert clock.slept == [pytest.approx(openf1.MIN_REQUEST_INTERVAL)]


def test_client_backs_off_on_429_then_raises_on_errors():
    clock = FakeClock()
    http = FakeHttp([FakeResponse(429), FakeResponse(200, []), FakeResponse(500)])
    client = openf1.OpenF1Client(http=http, sleep=clock.sleep, clock=clock)
    assert client.get("laps") == []
    assert openf1.RATE_LIMIT_BACKOFF in clock.slept
    with pytest.raises(requests.HTTPError):
        client.get("laps")


def test_year_range_is_clamped_to_openf1_seasons():
    assert openf1_ingest.openf1_year_range((2018, 2024)) == (2023, 2024)
    assert openf1_ingest.openf1_year_range((2018, 2022)) is None
    assert openf1_ingest.openf1_year_range((2026, 2026)) == (2026, 2026)


@pytest.fixture()
def races(db):
    db.add_all(
        [
            Season(year=2022),
            Season(year=2024),
            Status(id=1, description="Finished"),
            Constructor(id="c1", ref="red-bull", name="Red Bull"),
            Driver(
                id="d1", ref="max-verstappen", first_name="Max", last_name="Verstappen", code="VER"
            ),
        ]
    )
    for race_id, year, rnd in [("2022_01", 2022, 1), ("2024_01", 2024, 1), ("2024_02", 2024, 2)]:
        db.add(
            Race(
                id=race_id,
                season_year=year,
                round=rnd,
                name=race_id,
                circuit_id="circuit-1",
                date=datetime.date(year, 3, rnd),
            )
        )
        db.add(
            RaceResult(
                id=f"r-{race_id}",
                race_id=race_id,
                driver_id="d1",
                constructor_id="c1",
                position=1,
                position_text="1",
                points=25.0,
                status_id=1,
            )
        )
    db.add(
        QualifyingResult(
            id="q-1", race_id="2024_01", driver_id="d1", constructor_id="c1", position=1
        )
    )
    db.commit()


def test_lap_ingest_skips_pre_2023_and_unpublished_sessions(db, races, monkeypatch):
    fetched = []

    def fetch(client, year, race_date):
        fetched.append(race_date)
        if race_date == datetime.date(2024, 3, 2):
            return [], []
        return ["VER"], [{"driver": "VER", "lap_number": 1, "time_millis": 90_000}]

    monkeypatch.setattr(openf1_ingest, "fetch_race_laps", fetch)
    openf1_ingest.OpenF1LapTimeIngestor(db, client=object()).ingest()

    assert fetched == [datetime.date(2024, 3, 1), datetime.date(2024, 3, 2)]
    assert db.query(LapTime).filter_by(race_id="2024_01").count() == 1

    fetched.clear()
    openf1_ingest.OpenF1LapTimeIngestor(db, client=object()).ingest()
    assert fetched == [datetime.date(2024, 3, 2)]


def test_sector_ingest_fills_qualifying_rows(db, races, monkeypatch):
    monkeypatch.setattr(
        openf1_ingest,
        "fetch_qualifying_bests",
        lambda client, year, race_date: (
            ["VER"],
            {"VER": {"Q1": {"s1_ms": 30_000, "s2_ms": 31_000, "s3_ms": 32_000, "lap_ms": 93_000}}},
        ),
    )
    openf1_ingest.OpenF1QualifyingSectorIngestor(db, client=object()).ingest()
    assert db.get(QualifyingResult, "q-1").q1_s2_ms == 31_000


def test_a_network_failure_stops_the_run(db, races, monkeypatch):
    fetched = []

    def fetch(client, year, race_date):
        fetched.append(race_date)
        raise requests.ConnectionError("down")

    monkeypatch.setattr(openf1_ingest, "fetch_race_laps", fetch)
    openf1_ingest.OpenF1LapTimeIngestor(db, client=object()).ingest()
    assert fetched == [datetime.date(2024, 3, 1)]


RACE_CONTROL_FIXTURE = Path(__file__).parent / "fixtures" / "openf1" / "race_control_9636.json"


def test_message_drivers_from_text():
    text = "FIA STEWARDS: INCIDENT INVOLVING CARS 63 (RUS), 22 (TSU) AND 30 (LAW) NOTED"
    assert openf1.message_drivers({"message": text, "driver_number": None}, {}) == [
        "RUS",
        "TSU",
        "LAW",
    ]
    assert openf1.message_drivers({"message": "BLUE FLAG", "driver_number": 4}, {4: "NOR"}) == [
        "NOR"
    ]


def test_race_control_rows_fixture():
    messages = json.loads(RACE_CONTROL_FIXTURE.read_text())
    rows = openf1.race_control_rows(messages, {})
    assert len(rows) == 111
    penalty = next(
        r
        for r in rows
        if r["message"]
        == "FIA STEWARDS: 10 SECOND TIME PENALTY FOR CAR 81 (PIA) - CAUSING A COLLISION"
    )
    assert penalty["lap"] == 29
    assert penalty["drivers"] == ["PIA"]
    assert penalty["at"] == datetime.datetime.fromisoformat(
        next(m["date"] for m in messages if m["message"] == penalty["message"])
    )


def test_weather_rows_assign_laps():
    starts = [(T0, 1), (T0 + datetime.timedelta(seconds=90), 2)]
    samples = [
        {"date": at(offset), "rainfall": rain, "air_temperature": 20.0}
        for offset, rain in [(-60, 0), (0, 0), (89, 1), (120, 1)]
    ]
    rows = openf1.weather_rows(samples, starts)
    assert [r["lap"] for r in rows] == [None, 1, 1, 2]
    assert [r["rainfall"] for r in rows] == [False, False, True, True]
    assert rows[0]["air_c"] == 20.0


def test_lap_starts_takes_earliest():
    laps = [
        {"lap_number": 2, "date_start": at(91)},
        {"lap_number": 2, "date_start": at(90)},
        {"lap_number": 1, "date_start": at(0)},
        {"lap_number": 3, "date_start": None},
    ]
    assert openf1.lap_starts(laps) == [
        (T0, 1),
        (T0 + datetime.timedelta(seconds=90), 2),
    ]


class FakeConditionsClient:
    def __init__(self, race_control, laps=()):
        self.race_control = race_control
        self.laps = list(laps)
        self.requested = []

    def sessions(self, year):
        return [{"session_name": "Race", "session_key": 7, "meeting_key": 1, "date_start": at(0)}]

    def get(self, endpoint, **params):
        self.requested.append(endpoint)
        return {"race_control": self.race_control, "laps": self.laps}.get(endpoint, [])


def test_fetch_race_conditions_empty_when_unpublished():
    client = FakeConditionsClient([])
    assert openf1.fetch_race_conditions(client, 2025, T0.date()) == ([], {})
    assert client.requested == ["race_control"]


def test_fetch_race_conditions_collects_messages_and_weather():
    client = FakeConditionsClient(
        [
            {
                "date": at(10),
                "lap_number": 1,
                "category": "Flag",
                "message": "GREEN",
                "flag": "GREEN",
            }
        ],
        laps=[{"lap_number": 1, "date_start": at(5)}],
    )
    acronyms, data = openf1.fetch_race_conditions(client, 2025, T0.date())
    assert acronyms == []
    assert len(data["messages"]) == 1
    assert data["weather"] == []
    assert client.requested == ["race_control", "drivers", "laps", "weather"]


def test_fetch_race_conditions_stays_outstanding_without_laps():
    client = FakeConditionsClient(
        [{"date": at(10), "lap_number": 1, "category": "Flag", "message": "GREEN", "flag": "GREEN"}]
    )
    assert openf1.fetch_race_conditions(client, 2025, T0.date()) == ([], {})

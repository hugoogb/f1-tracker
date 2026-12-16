import datetime

import pytest

from src.db.models import (
    Circuit,
    Constructor,
    Driver,
    LapTime,
    QualifyingResult,
    Race,
    RaceResult,
    Season,
)
from src.ingestion.full_load import _started_sql
from tests.test_chat_tools_data import call

EXPLORE = "/api/records/explore"
NOT_STARTED = ("DNQ", "DNPQ", "DNS", "DNP", "EX")


def _add_result(db, race, driver, team, finish, quali=None):
    position = finish if isinstance(finish, int) else None
    db.add(
        RaceResult(
            race_id=race,
            driver_id=driver,
            constructor_id=team,
            position=position,
            position_text=str(finish),
            points=10.0 if position == 1 else 0.0,
        )
    )
    if quali is not None:
        db.add(
            QualifyingResult(
                race_id=race, driver_id=driver, constructor_id=team, position=quali or None
            )
        )


def _add_laps(db, race, positions):
    for driver, laps in positions.items():
        for number, position in enumerate(laps, start=1):
            db.add(LapTime(race_id=race, driver_id=driver, lap_number=number, position=position))


@pytest.fixture()
def grid(db):
    db.add(Circuit(id="c", ref="c", name="C", country="Italy"))
    for key, nationality in (("ann", "British"), ("bob", "British"), ("cat", "Thai")):
        db.add(
            Driver(id=key, ref=key, first_name=key, last_name=key.title(), nationality=nationality)
        )
    for key in ("one", "two"):
        db.add(Constructor(id=key, ref=key, name=key.title(), nationality="British"))
    for year, rounds in ((1990, 5), (2018, 2), (2019, 2)):
        db.add(Season(year=year))
        for number in range(1, rounds + 1):
            db.add(
                Race(
                    id=f"{year}-{number}",
                    season_year=year,
                    round=number,
                    name=f"GP {number}",
                    circuit_id="c",
                    date=datetime.date(year, 3, number),
                )
            )
    db.flush()

    for number, text in enumerate(NOT_STARTED, start=1):
        _add_result(db, f"1990-{number}", "ann", "one", 1, quali=2)
        _add_result(db, f"1990-{number}", "bob", "one", text, quali=30)
    _add_result(db, "2018-1", "ann", "one", 1, quali=1)
    _add_result(db, "2018-1", "bob", "one", 4, quali=2)
    _add_result(db, "2018-1", "cat", "two", "DNF", quali=3)
    _add_result(db, "2018-2", "ann", "one", "DNF", quali=0)
    _add_result(db, "2018-2", "bob", "one", 2, quali=4)
    _add_result(db, "2018-2", "cat", "two", 3, quali=1)
    _add_result(db, "2019-1", "ann", "two", 1, quali=1)
    _add_result(db, "2019-1", "cat", "two", "DSQ", quali=2)
    _add_result(db, "2019-2", "ann", "two", 2, quali=2)
    _add_laps(db, "2018-1", {"ann": [1, 2, 1], "bob": [2, 1, 2], "cat": [3, 3, None]})
    _add_laps(db, "2018-2", {"ann": [2], "bob": [3, 1], "cat": [1, 2]})
    _add_laps(db, "2019-1", {"ann": [1], "cat": [2]})
    db.commit()


def explore(client, entity, category, query=""):
    response = client.get(f"{EXPLORE}?entity={entity}&category={category}{query}")
    assert response.status_code == 200, response.text
    return response.json()


def table(payload):
    key = payload["entity"]
    return {row[key]["ref"]: row["value"] for row in payload["data"]}


def test_entries_that_never_started_are_not_starts(client, grid):
    records = client.get("/api/records").json()["drivers"]["mostStarts"]
    assert {r["driver"]["ref"]: r["count"] for r in records} == {"ann": 9, "bob": 2, "cat": 3}
    assert table(explore(client, "driver", "starts")) == {"ann": 9, "bob": 2, "cat": 3}
    assert table(explore(client, "constructor", "starts")) == {"one": 9, "two": 5}


def test_starts_filter_rates_and_floors(client, grid):
    rates = explore(client, "driver", "podium_rate", "&min_starts=2")
    assert table(rates)["bob"] == 0.5
    assert "bob" not in table(explore(client, "driver", "podium_rate", "&min_starts=3"))
    assert table(explore(client, "constructor", "win_rate", "&min_starts=1"))["one"] == 0.6667


def test_career_and_season_counts_exclude_non_starts(client, grid):
    stats = client.get("/api/drivers/bob").json()["stats"]
    assert (stats["total_races"], stats["wins"], stats["podiums"]) == (2, 0, 1)
    seasons = client.get("/api/drivers/bob/seasons").json()["seasons"]
    assert {s["year"]: s["races"] for s in seasons} == {2018: 2, 1990: 0}

    assert client.get("/api/constructors/one").json()["stats"]["total_entries"] == 7
    seasons = client.get("/api/constructors/one/seasons").json()["seasons"]
    assert {s["year"]: s["races"] for s in seasons} == {2018: 2, 1990: 5}


def test_comparison_counts_only_races_both_started(client, grid):
    data = client.get("/api/compare/drivers?d1=ann&d2=bob").json()
    assert data["headToHead"] == {"driver1Wins": 1, "driver2Wins": 1, "totalRaces": 2}


def test_view_sql_is_built_from_the_shared_definition():
    sql = _started_sql()
    assert "rr.position_text" in sql
    assert all(f"'{text}'" in sql for text in (*NOT_STARTED, "W"))


def test_average_finish_uses_classified_results_and_says_how_many(client, grid):
    payload = explore(client, "driver", "avg_finish", "&min_starts=1")
    assert payload["sort"] == "asc" and payload["format"] == "average"
    assert payload["sampleLabel"] == "Classified finishes"
    assert [
        (r["driver"]["ref"], r["value"], r["sample"], r["starts"]) for r in payload["data"]
    ] == [
        ("ann", 1.125, 8, 9),
        ("bob", 3.0, 2, 2),
        ("cat", 3.0, 1, 3),
    ]
    assert list(table(explore(client, "driver", "avg_finish", "&min_starts=1&sort=desc")))[-1] == (
        "ann"
    )


def test_average_floor_counts_results_and_scales_to_the_range(client, grid):
    assert "cat" not in table(explore(client, "driver", "avg_finish", "&min_starts=2"))
    assert explore(client, "driver", "avg_finish")["minStarts"] == 5
    one_season = explore(client, "driver", "avg_finish", "&year_from=2018&year_to=2018")
    assert one_season["minStarts"] == 1
    assert explore(client, "driver", "avg_finish", "&min_starts=0")["minStarts"] == 1


def test_constructor_average_is_over_every_car(client, grid):
    payload = explore(
        client, "constructor", "avg_finish", "&year_from=2018&year_to=2018&min_starts=1"
    )
    assert table(payload) == {"one": 2.3333, "two": 3.0}
    assert "all of a constructor's cars" in payload["note"]


def test_average_qualifying_ignores_missing_positions(client, grid):
    payload = explore(client, "driver", "avg_qualifying", "&year_from=2018&year_to=2018")
    by_ref = {r["driver"]["ref"]: (r["value"], r["sample"]) for r in payload["data"]}
    assert by_ref == {"ann": (1.0, 1), "bob": (3.0, 2), "cat": (2.0, 2)}


def test_races_led_counts_a_race_once_and_reports_coverage(client, grid):
    drivers = explore(client, "driver", "races_led")
    assert table(drivers) == {"ann": 2, "bob": 2, "cat": 1}
    assert {r["driver"]["ref"]: r["sample"] for r in drivers["data"]}["ann"] == 3
    assert drivers["coverage"] == {
        "firstSeason": 2018,
        "racesCovered": 3,
        "racesRaced": 9,
        "racesRacedSinceFirstSeason": 4,
        "lastRaceCovered": {"year": 2019, "round": 1, "name": "GP 1"},
    }
    assert "covers 3 of the 4 races run since 2018" in drivers["note"]
    assert "not counted as zero" in drivers["note"]
    assert table(explore(client, "constructor", "races_led")) == {"one": 2, "two": 2}


def test_races_led_before_the_data_starts_is_missing_not_zero(client, grid):
    payload = explore(client, "driver", "races_led", "&year_from=1990&year_to=1990")
    assert payload["data"] == []
    assert payload["coverage"]["racesCovered"] == 0
    assert "no lap-by-lap data before 2018" in payload["note"]


def test_one_competitor_by_ref(client, grid):
    def row(category, query):
        (only,) = explore(client, "driver", category, query)["data"]
        return only["value"], only["rank"]

    assert row("avg_finish", "&ref=bob&min_starts=2") == (3.0, 2)
    assert row("avg_finish", "&ref=cat&min_starts=2") == (3.0, None)
    assert row("wins", "&ref=bob") == (0, None)
    assert row("races_led", "&ref=bob&year_from=1990&year_to=1990") == (None, None)
    assert row("races_led", "&ref=cat&year_from=2019&year_to=2019") == (0, None)
    assert row("avg_finish", "&ref=bob&year_from=1990&year_to=1990") == (None, None)
    assert client.get(f"{EXPLORE}?entity=driver&category=wins&ref=zed").status_code == 404


def test_pace_endpoints_carry_the_overall_average(client, grid):
    driver = client.get("/api/drivers/ann/pace").json()
    assert driver["overall"] == {
        "avgQualiPosition": 1.75,
        "avgRacePosition": 1.12,
        "qualiCount": 8,
        "raceCount": 8,
        "starts": 9,
    }
    team = client.get("/api/constructors/one/pace").json()
    assert team["constructorRef"] == "one"
    assert team["seasons"][-1] == {
        "year": 2018,
        "avgQualiPosition": 2.33,
        "avgRacePosition": 2.33,
        "qualiCount": 3,
        "raceCount": 3,
        "delta": 0.0,
    }
    assert client.get("/api/constructors/nope/pace").status_code == 404


def test_pace_of_a_driver_with_no_result(client, grid, db):
    db.add(Driver(id="new", ref="new", first_name="N", last_name="New"))
    db.commit()
    data = client.get("/api/drivers/new/pace").json()
    assert data["seasons"] == []
    assert data["overall"]["avgRacePosition"] is None


def test_get_records_answers_for_a_named_competitor(db, grid):
    base = {
        "entity": "constructor",
        "category": "races_led",
        "year_from": 2018,
        "year_to": 2018,
        "nationality": None,
        "min_starts": None,
        "limit": 1,
        "ref": "two",
    }
    out = call(db, "get_records", base)
    assert out["rows"][0]["value"] == 1 and out["rows"][0]["sample"] == 2
    assert out["coverage"]["racesCovered"] == 2

    missing = call(db, "get_records", {**base, "year_from": 1990, "year_to": 1990})
    assert missing["rows"][0]["value"] is None and "not zero" in missing["rankNote"]

    average = {**base, "entity": "driver", "category": "avg_finish", "ref": "ann"}
    out = call(db, "get_records", {**average, "year_from": None, "year_to": None})
    assert out["rows"][0]["value"] == 1.12 and out["sampleMeans"] == "Classified finishes"
    assert "search tool" in call(db, "get_records", {**base, "ref": "nope"})["error"]

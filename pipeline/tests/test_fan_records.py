import datetime
import json

import pytest

import src.chat.tools  # noqa: F401
from src.api.routers.fan_records import age_on
from src.chat.constants import MAX_TOOL_RESULT_CHARS
from src.chat.tools.registry import run_tool
from src.db.models import Circuit, Constructor, Driver, QualifyingResult, Race, RaceResult, Season

BORN = datetime.date(1990, 6, 15)


@pytest.fixture()
def grid(db):
    db.add(Circuit(id="c", ref="c", name="Circuit", country="Italy"))
    db.add(Constructor(id="t", ref="t", name="Team"))
    seasons: set[int] = set()
    drivers: set[str] = set()

    def race(year, round_, results, *, date=None, pole=None):
        if year not in seasons:
            seasons.add(year)
            db.add(Season(year=year))
        race_id = f"{year}-{round_}"
        db.add(
            Race(
                id=race_id,
                season_year=year,
                round=round_,
                name=f"Race {round_}",
                circuit_id="c",
                date=date or datetime.date(year, 1, round_),
            )
        )
        for number, (ref, result) in enumerate(results.items(), start=1):
            if ref not in drivers:
                drivers.add(ref)
                db.add(
                    Driver(
                        id=ref,
                        ref=ref,
                        first_name=ref.title(),
                        last_name="Driver",
                        date_of_birth=None if ref == "undated" else BORN,
                    )
                )
            row = result if isinstance(result, dict) else {"finish": result}
            finish = row["finish"]
            classified = isinstance(finish, int)
            db.add(
                RaceResult(
                    race_id=race_id,
                    driver_id=ref,
                    constructor_id="t",
                    number=row.get("number", number),
                    position=finish if classified else None,
                    position_text=str(finish),
                    points=row.get("points", 11 - finish if classified and finish <= 10 else 0),
                )
            )
        if pole:
            db.add(
                QualifyingResult(race_id=race_id, driver_id=pole, constructor_id="t", position=1)
            )
        db.commit()

    return race


def fetch(client, record, **params):
    response = client.get(f"/api/fan-records/{record}", params=params)
    assert response.status_code == 200
    return response.json()


def by_ref(payload):
    return {row["driver"]["ref"]: row for row in payload["data"]}


def test_unknown_record_and_bad_limit_are_refused(client):
    assert client.get("/api/fan-records/most-crashes").status_code == 422
    assert client.get("/api/fan-records/youngest-race-winners?limit=51").status_code == 422


@pytest.mark.parametrize(
    "record",
    ["most-podiums-without-a-win", "longest-winning-streak", "best-pole-to-win-conversion"],
)
def test_empty_database(client, record):
    payload = fetch(client, record)
    assert payload["data"] == [] and payload["total"] == 0


def test_podiums_without_a_win_skips_winners_and_shares_a_rank(client, grid):
    grid(2020, 1, {"ace": 1, "bridesmaid": 2, "other": 3})
    grid(2020, 2, {"ace": 1, "other": 2, "bridesmaid": 3, "back": 4})
    grid(2020, 3, {"ace": 4, "bridesmaid": "DNS", "other": "DNF", "back": 3})
    payload = fetch(client, "most-podiums-without-a-win")
    rows = by_ref(payload)
    assert "ace" not in rows
    assert (rows["bridesmaid"]["value"], rows["bridesmaid"]["starts"]) == (2, 2)
    assert (rows["other"]["value"], rows["other"]["starts"]) == (2, 3)
    assert rows["bridesmaid"]["rank"] == rows["other"]["rank"] == 1
    assert rows["back"]["rank"] == 3
    assert rows["bridesmaid"]["firstRace"]["round"] == 1
    assert rows["bridesmaid"]["lastRace"]["round"] == 2


def test_two_drivers_sharing_a_classified_car_both_get_the_podium(client, grid):
    grid(1955, 1, {"ace": 1, "one": {"finish": 3, "number": 8}, "two": {"finish": 3, "number": 8}})
    rows = by_ref(fetch(client, "most-podiums-without-a-win"))
    assert rows["one"]["value"] == rows["two"]["value"] == 1


def test_a_possible_shared_win_is_omitted_rather_than_called_winless(client, grid):
    grid(1950, 1, {"ace": 1, "fagioli": 2, "bystander": 3})
    grid(
        1951,
        1,
        {
            "bystander": 2,
            "fangio": {"finish": 11, "number": 4},
            "fagioli": {"finish": 11, "number": 4},
        },
    )
    payload = fetch(client, "most-podiums-without-a-win")
    assert set(by_ref(payload)) == {"bystander"}
    assert [o["driver"]["ref"] for o in payload["omitted"]] == ["fagioli"]
    assert payload["omitted"][0]["race"]["year"] == 1951


def test_starts_before_first_win_ignores_races_not_started(client, grid):
    grid(2020, 1, {"late": 5, "ace": 1})
    grid(2020, 2, {"late": "DNQ", "ace": 1})
    grid(2020, 3, {"late": "DNF", "ace": 2})
    grid(2020, 4, {"late": 1, "ace": 2})
    grid(2020, 5, {"late": 1, "ace": 2})
    rows = by_ref(fetch(client, "most-starts-before-first-win"))
    assert rows["late"]["value"] == 2
    assert rows["late"]["race"]["round"] == 4
    assert rows["ace"]["value"] == 0


def test_a_missed_race_does_not_break_a_streak_but_is_counted(client, grid):
    grid(2020, 1, {"ace": 1, "x": 2})
    grid(2020, 2, {"x": 1})
    grid(2020, 3, {"ace": "DNS", "x": 1})
    grid(2021, 1, {"ace": 1, "x": 2})
    grid(2021, 2, {"ace": "DNF", "x": 2})
    row = by_ref(fetch(client, "longest-winning-streak"))["ace"]
    assert (row["value"], row["missedRaces"], row["active"]) == (2, 2, False)
    assert (row["firstRace"]["year"], row["lastRace"]["year"]) == (2020, 2021)


@pytest.mark.parametrize("finish", ["DNF", "DSQ", "NC", 4])
def test_a_started_race_without_the_result_breaks_the_streak(client, grid, finish):
    grid(2020, 1, {"ace": 1})
    grid(2020, 2, {"ace": 1})
    grid(2020, 3, {"ace": finish})
    grid(2020, 4, {"ace": 3})
    rows = by_ref(fetch(client, "longest-podium-streak"))
    assert rows["ace"]["value"] == 2 and rows["ace"]["active"] is False


def test_active_needs_the_latest_start_and_the_latest_season(client, grid):
    grid(2019, 1, {"retired": 1, "current": 4})
    grid(2019, 2, {"retired": 1, "current": 3})
    grid(2020, 1, {"current": 1, "injured": 2, "x": 3})
    grid(2020, 2, {"current": 2, "injured": 1, "x": 3})
    grid(2020, 3, {"current": 3, "x": 1})
    rows = by_ref(fetch(client, "longest-podium-streak"))
    assert rows["retired"]["active"] is False
    assert rows["current"]["active"] is True and rows["current"]["value"] == 4
    assert rows["injured"]["active"] is True


def test_the_longest_running_streak_is_reported_even_when_it_is_not_a_career_best(client, grid):
    for round_, order in enumerate(["ab", "ab", "ab", "ca", "ab", "ab"], start=1):
        grid(2020, round_, {order[0]: 1, order[1]: 2})
    payload = fetch(client, "longest-winning-streak")
    assert by_ref(payload)["a"]["value"] == 3 and by_ref(payload)["a"]["active"] is False
    (running,) = payload["running"]
    assert (running["driver"]["ref"], running["value"]) == ("a", 2)
    assert running["firstRace"]["round"] == 5


def test_the_more_recent_of_two_equal_streaks_is_shown(client, grid):
    for round_, finish in enumerate([1, 1, 5, 1, 1], start=1):
        grid(2020, round_, {"ace": finish})
    row = by_ref(fetch(client, "longest-winning-streak"))["ace"]
    assert row["firstRace"]["round"] == 4 and row["active"] is True


def test_points_streak_follows_points_awarded_not_position(client, grid):
    grid(1955, 1, {"ace": {"finish": 1, "points": 8}, "six": {"finish": 6, "points": 0}})
    grid(1955, 2, {"ace": {"finish": "DNF", "points": 1}, "six": {"finish": 6, "points": 0}})
    rows = by_ref(fetch(client, "longest-points-streak"))
    assert rows["ace"]["value"] == 2 and "six" not in rows


def test_future_races_are_ignored(client, grid):
    ahead = datetime.date.today() + datetime.timedelta(days=7)
    grid(2020, 1, {"ace": 1})
    grid(2020, 2, {"ace": 1})
    grid(ahead.year, 1, {"ace": 5}, date=ahead)
    row = by_ref(fetch(client, "longest-winning-streak"))["ace"]
    assert row["active"] is True


def test_ages_use_the_race_date_and_skip_unknown_birth_dates(client, grid):
    grid(2010, 1, {"ace": 1}, date=datetime.date(2010, 6, 14))
    grid(2010, 2, {"ace": 1}, date=datetime.date(2010, 6, 15))
    grid(2010, 3, {"undated": 1}, date=datetime.date(2010, 7, 1))
    young = fetch(client, "youngest-race-winners")
    assert young["total"] == 1
    assert (young["data"][0]["value"], young["data"][0]["days"]) == (19, 364)
    old = fetch(client, "oldest-race-winners")["data"][0]
    assert (old["value"], old["days"], old["race"]["round"]) == (20, 0, 2)


def test_a_possible_older_winner_is_reported_with_their_age(client, grid):
    grid(2010, 1, {"ace": 1})
    grid(
        2012,
        1,
        {
            "ace": 2,
            "a": {"finish": "DNF", "number": 18},
            "b": {"finish": "DNF", "number": 18},
        },
    )
    payload = fetch(client, "oldest-race-winners")
    assert set(by_ref(payload)) == {"ace"}
    assert [(o["driver"]["ref"], o["value"]) for o in payload["omitted"]] == [("a", 21), ("b", 21)]


def test_omitted_drivers_outside_the_shown_rows_are_dropped(client, grid):
    grid(2000, 1, {"ace": 1})
    grid(2001, 1, {"x": 1})
    shared = {"a": {"finish": 9, "number": 4}, "b": {"finish": 9, "number": 4}}
    grid(2012, 1, shared)
    assert fetch(client, "youngest-race-winners", limit=1)["omitted"] == []
    assert len(fetch(client, "oldest-race-winners", limit=1)["omitted"]) == 2


def test_age_on_handles_leap_day_birthdays():
    leap = datetime.date(2000, 2, 29)
    assert age_on(leap, datetime.date(2019, 2, 28)) == (18, 364)
    assert age_on(leap, datetime.date(2019, 3, 1)) == (19, 0)
    assert age_on(leap, datetime.date(2020, 2, 29)) == (20, 0)


def test_pole_conversion_applies_the_floor_and_skips_races_without_a_winner(client, grid):
    for round_ in range(1, 11):
        grid(
            2020, round_, {"ace": 1 if round_ <= 6 else 2, "x": 2 if round_ <= 6 else 1}, pole="ace"
        )
    grid(2020, 11, {"ace": 2, "x": 3}, pole="ace")
    for round_ in range(1, 10):
        grid(2021, round_, {"x": 1}, pole="x")
    payload = fetch(client, "best-pole-to-win-conversion")
    assert payload["minPoles"] == 10
    (row,) = payload["data"]
    assert (row["driver"]["ref"], row["value"], row["wins"], row["poles"]) == ("ace", 0.6, 6, 10)


def test_a_pole_the_driver_could_not_start_counts_as_not_converted(client, grid):
    for round_ in range(1, 10):
        grid(2020, round_, {"ace": 1}, pole="ace")
    grid(2020, 10, {"ace": "DNS", "x": 1}, pole="ace")
    (row,) = fetch(client, "best-pole-to-win-conversion")["data"]
    assert (row["wins"], row["poles"]) == (9, 10)


def test_chat_tool_links_the_page_and_stays_within_the_result_cap(db, grid):
    for round_ in range(1, 4):
        grid(2020, round_, {f"driver-{round_}": 1, "longname" * 4: 2})
    for record in ("youngest-race-winners", "most-podiums-without-a-win"):
        raw = run_tool(db, "get_fan_records", {"record": record, "limit": 99})
        out = json.loads(raw)
        assert len(raw) < MAX_TOOL_RESULT_CHARS
        assert out["href"] == f"/records/drivers/{record}"
        assert out["rows"][0]["href"].startswith("/drivers/")
    out = json.loads(
        run_tool(db, "get_fan_records", {"record": "youngest-race-winners", "limit": 1})
    )
    assert out["rows"][0]["value"].endswith("days")
    assert out["rows"][0]["race"]["href"] == "/seasons/2020/races/1"

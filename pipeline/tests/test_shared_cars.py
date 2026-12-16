import pytest

from src.db.models import Circuit, Constructor, Driver, Race, RaceResult, Season


@pytest.fixture()
def shared_win(db):
    db.add(Season(year=1957))
    db.add(Circuit(id="aintree", ref="aintree", name="Aintree"))
    db.add(Race(id="r", season_year=1957, round=5, name="British Grand Prix", circuit_id="aintree"))
    for team in ("vanwall", "ferrari"):
        db.add(Constructor(id=team, ref=team, name=team))
    finishes = [
        ("moss", "vanwall", 1, 5),
        ("brooks", "vanwall", 1, 4),
        ("musso", "ferrari", 2, 6),
        ("hawthorn", "ferrari", 3, 4),
    ]
    for driver, team, position, points in finishes:
        db.add(Driver(id=driver, ref=driver, first_name="A", last_name=driver))
        db.add(
            RaceResult(
                id=f"r_{driver}",
                race_id="r",
                driver_id=driver,
                constructor_id=team,
                position=position,
                position_text=str(position),
                points=points,
            )
        )
    db.commit()


def test_a_shared_win_is_one_win_for_the_team_everywhere(client, shared_win):
    stats = client.get("/api/constructors/vanwall").json()["stats"]
    (season,) = client.get("/api/constructors/vanwall/seasons").json()["seasons"]
    (record,) = client.get("/api/records").json()["constructors"]["mostWins"][:1]
    compare = client.get(
        "/api/seasons/1957/compare/constructors", params={"c1": "vanwall", "c2": "ferrari"}
    ).json()
    assert (stats["wins"], stats["podiums"]) == (1, 1)
    assert (season["wins"], season["podiums"]) == (1, 1)
    assert (record["constructor"]["ref"], record["count"]) == ("vanwall", 1)
    assert compare["aggregates"]["wins"]["a"] == 1
    assert (compare["aggregates"]["podiums"]["a"], compare["aggregates"]["podiums"]["b"]) == (1, 2)


@pytest.mark.parametrize(
    ("category", "values"),
    [("wins", {"vanwall": 1}), ("podiums", {"ferrari": 2, "vanwall": 1})],
)
def test_the_explorer_counts_cars_for_teams(client, shared_win, category, values):
    rows = client.get(
        "/api/records/explore", params={"entity": "constructor", "category": category}
    ).json()["data"]
    assert {row["constructor"]["ref"]: row["value"] for row in rows} == values


def test_both_drivers_are_credited_with_the_win(client, shared_win):
    for driver in ("moss", "brooks"):
        assert client.get(f"/api/drivers/{driver}").json()["stats"]["wins"] == 1

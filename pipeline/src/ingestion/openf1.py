"""OpenF1 session extraction — network in, lap, race control and weather rows out, no database.

OpenF1 republishes Formula 1's timing feed and serves every session from 2023 free, with no
account, to any IP — including the VPS, which `livetiming.formula1.com` refuses. The transforms
here turn its endpoints into the rows the writers (`write_lap_rows`, `write_quali_sectors`)
take, keyed by the three-letter abbreviation, matching the rows loaded from Fast-F1 before it
needed an F1 TV account, so nothing downstream can tell the two sources apart.

Two places where the feeds differ, both measured against those stored Fast-F1 rows:

* OpenF1's stint `lap_start` is not always the out-lap the stored rows start a stint on, so
  stints are realigned to the laps OpenF1 itself flags as pit out-laps (`_stint_starts`).
* Position is a time series, not a per-lap value: a lap's position is the last one published
  before the lap ended.
"""

import bisect
import re
import time
from collections.abc import Callable
from datetime import date, datetime, timedelta

import requests

OPENF1_URL = "https://api.openf1.org/v1/"

FIRST_OPENF1_YEAR = 2023

MIN_REQUEST_INTERVAL = 2.1

RATE_LIMIT_RETRIES = 4

RATE_LIMIT_BACKOFF = 15.0

REQUEST_TIMEOUT = 60

SESSION_DATE_TOLERANCE_DAYS = 1

SESSION_RACE = "Race"
SESSION_QUALIFYING = "Qualifying"

QUALIFYING_PHASES = (1, 2, 3)

DRIVER_IN_TEXT = re.compile(r"(\d+) \(([A-Z]{3})\)")


class OpenF1Client:
    """GETs against OpenF1 at no more than its free tier allows (30 a minute).

    A 404 is OpenF1's answer to a query with no rows, so it comes back as an empty list. A 429
    waits and retries; anything else raises `requests.RequestException`.
    """

    def __init__(
        self,
        http: requests.Session | None = None,
        sleep: Callable[[float], None] = time.sleep,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.http = http or requests.Session()
        self.http.headers.setdefault("User-Agent", "f1-tracker-ingest")
        self.sleep = sleep
        self.clock = clock
        self._last_request: float | None = None
        self._sessions: dict[int, list[dict]] = {}

    def _pace(self) -> None:
        if self._last_request is None:
            return
        wait = MIN_REQUEST_INTERVAL - (self.clock() - self._last_request)
        if wait > 0:
            self.sleep(wait)

    def get(self, endpoint: str, **params) -> list[dict]:
        for attempt in range(RATE_LIMIT_RETRIES + 1):
            self._pace()
            response = self.http.get(OPENF1_URL + endpoint, params=params, timeout=REQUEST_TIMEOUT)
            self._last_request = self.clock()
            if response.status_code == 404:
                return []
            if response.status_code == 429 and attempt < RATE_LIMIT_RETRIES:
                self.sleep(RATE_LIMIT_BACKOFF * (attempt + 1))
                continue
            response.raise_for_status()
            return response.json()
        raise AssertionError("unreachable")

    def sessions(self, year: int) -> list[dict]:
        if year not in self._sessions:
            self._sessions[year] = self.get("sessions", year=year)
        return self._sessions[year]


def _timestamp(value: str | None) -> datetime | None:
    return datetime.fromisoformat(value) if value else None


def _ms(seconds: float | None) -> int | None:
    return round(seconds * 1000) if seconds is not None else None


def find_session(sessions: list[dict], race_date: date, name: str) -> dict | None:
    """The weekend's session called `name`, found through its race.

    The race is matched on f1db's date, which is local, against OpenF1's UTC start, so a day
    either way is allowed (Las Vegas starts on Sunday in UTC and Saturday locally). The other
    sessions are then taken from the same meeting.
    """
    races = [
        s
        for s in sessions
        if s.get("session_name") == SESSION_RACE
        and not s.get("is_cancelled")
        and s.get("date_start")
        and abs((_timestamp(s["date_start"]).date() - race_date).days)
        <= SESSION_DATE_TOLERANCE_DAYS
    ]
    if len(races) != 1:
        return None
    if name == SESSION_RACE:
        return races[0]
    meeting = races[0].get("meeting_key")
    return next(
        (s for s in sessions if s.get("meeting_key") == meeting and s.get("session_name") == name),
        None,
    )


def driver_acronyms(drivers: list[dict]) -> dict[int, str]:
    return {
        d["driver_number"]: d["name_acronym"]
        for d in drivers
        if d.get("driver_number") is not None and d.get("name_acronym")
    }


def _laps_by_driver(laps: list[dict]) -> dict[int, dict[int, dict]]:
    by_driver: dict[int, dict[int, dict]] = {}
    for lap in laps:
        if lap.get("driver_number") is None or lap.get("lap_number") is None:
            continue
        by_driver.setdefault(lap["driver_number"], {})[lap["lap_number"]] = lap
    return by_driver


def _stint_starts(
    stints: list[dict], laps: dict[int, dict[int, dict]]
) -> dict[int, list[tuple[int, dict]]]:
    """Each driver's stints with the lap each one really starts on.

    The stored rows start a stint on the out-lap. OpenF1's `lap_start` is that out-lap in some
    sessions, the in-lap before it in others, and in some recent races lap 2 for one or two
    drivers whatever lap they actually stopped on. So every stint after the first is moved to the
    first out-lap at or after its `lap_start` that an earlier stint has not taken.
    """
    starts: dict[int, list[tuple[int, dict]]] = {}
    for stint in sorted(stints, key=lambda s: s.get("stint_number") or 0):
        number = stint.get("driver_number")
        if stint.get("lap_start") is None or number is None:
            continue
        start = stint["lap_start"]
        driver_starts = starts.setdefault(number, [])
        if driver_starts:
            taken = {s for s, _ in driver_starts}
            out_laps = sorted(
                n
                for n, lap in laps.get(number, {}).items()
                if lap.get("is_pit_out_lap") and n >= start and n not in taken
            )
            if out_laps:
                start = out_laps[0]
        driver_starts.append((start, stint))
    return starts


def _stint_on(starts: list[tuple[int, dict]], lap_number: int) -> tuple[int, dict] | None:
    current = None
    for start, stint in starts:
        if start <= lap_number:
            current = (start, stint)
    return current


def _positions_by_driver(positions: list[dict]) -> dict[int, tuple[list[datetime], list[int]]]:
    series: dict[int, tuple[list[datetime], list[int]]] = {}
    for p in sorted(positions, key=lambda p: p.get("date") or ""):
        if p.get("driver_number") is None or p.get("position") is None or not p.get("date"):
            continue
        times, values = series.setdefault(p["driver_number"], ([], []))
        times.append(_timestamp(p["date"]))
        values.append(p["position"])
    return series


def _lap_end(lap: dict, next_lap: dict | None) -> datetime | None:
    if next_lap and next_lap.get("date_start"):
        return _timestamp(next_lap["date_start"])
    if lap.get("date_start") and lap.get("lap_duration") is not None:
        return _timestamp(lap["date_start"]) + timedelta(seconds=lap["lap_duration"])
    return None


def race_lap_rows(
    acronyms: dict[int, str],
    laps: list[dict],
    stints: list[dict],
    positions: list[dict],
) -> list[dict]:
    """A race's laps as `write_lap_rows` takes them."""
    by_driver = _laps_by_driver(laps)
    starts = _stint_starts(stints, by_driver)
    position_series = _positions_by_driver(positions)

    rows: list[dict] = []
    for number, driver_laps in by_driver.items():
        abbr = acronyms.get(number)
        if not abbr:
            continue
        for lap_number in sorted(driver_laps):
            lap = driver_laps[lap_number]

            position = None
            end = _lap_end(lap, driver_laps.get(lap_number + 1))
            if end is not None and number in position_series:
                times, values = position_series[number]
                i = bisect.bisect_right(times, end) - 1
                position = values[i] if i >= 0 else None

            stint = _stint_on(starts.get(number, []), lap_number)
            tyre_life = None
            if stint and stint[1].get("tyre_age_at_start") is not None:
                tyre_life = stint[1]["tyre_age_at_start"] + lap_number - stint[0] + 1

            rows.append(
                {
                    "driver": abbr,
                    "lap_number": int(lap_number),
                    "position": position,
                    "time_millis": _ms(lap.get("lap_duration")),
                    "sector1_ms": _ms(lap.get("duration_sector_1")),
                    "sector2_ms": _ms(lap.get("duration_sector_2")),
                    "sector3_ms": _ms(lap.get("duration_sector_3")),
                    "compound": stint[1].get("compound") if stint else None,
                    "stint": stint[1].get("stint_number") if stint else None,
                    "tyre_life": tyre_life,
                }
            )
    return rows


def qualifying_bests(
    acronyms: dict[int, str],
    laps: list[dict],
    race_control: list[dict],
) -> dict[str, dict[str, dict]]:
    """Each driver's fastest lap per segment, in the shape of `extract_qualifying_bests`.

    A lap belongs to the segment named by the last race control message carrying a qualifying
    phase before the lap started, so a lap begun before a segment's chequered flag counts in that
    segment, and a red-flagged segment that restarts stays one segment.
    """
    phases = sorted(
        (_timestamp(m["date"]), m["qualifying_phase"])
        for m in race_control
        if m.get("qualifying_phase") in QUALIFYING_PHASES and m.get("date")
    )
    if not phases:
        return {}
    phase_times = [t for t, _ in phases]

    bests: dict[str, dict[str, dict]] = {}
    for lap in laps:
        abbr = acronyms.get(lap.get("driver_number"))
        lap_ms = _ms(lap.get("lap_duration"))
        start = _timestamp(lap.get("date_start"))
        if not abbr or lap_ms is None or start is None:
            continue
        i = bisect.bisect_right(phase_times, start) - 1
        if i < 0:
            continue
        label = f"Q{phases[i][1]}"
        current = bests.setdefault(abbr, {}).get(label)
        if current is not None and current["lap_ms"] <= lap_ms:
            continue
        bests[abbr][label] = {
            "s1_ms": _ms(lap.get("duration_sector_1")),
            "s2_ms": _ms(lap.get("duration_sector_2")),
            "s3_ms": _ms(lap.get("duration_sector_3")),
            "lap_ms": lap_ms,
        }
    return bests


def fetch_race_laps(
    client: OpenF1Client, year: int, race_date: date
) -> tuple[list[str], list[dict]]:
    """(driver abbreviations, lap rows) for one race; empty when OpenF1 has none yet."""
    session = find_session(client.sessions(year), race_date, SESSION_RACE)
    if session is None:
        return [], []
    key = session["session_key"]
    laps = client.get("laps", session_key=key)
    if not laps:
        return [], []
    acronyms = driver_acronyms(client.get("drivers", session_key=key))
    rows = race_lap_rows(
        acronyms,
        laps,
        client.get("stints", session_key=key),
        client.get("position", session_key=key),
    )
    return sorted(set(acronyms.values())), rows


def fetch_qualifying_bests(
    client: OpenF1Client, year: int, race_date: date
) -> tuple[list[str], dict[str, dict]]:
    """(driver abbreviations, bests) for one weekend's qualifying; empty when there is none yet."""
    session = find_session(client.sessions(year), race_date, SESSION_QUALIFYING)
    if session is None:
        return [], {}
    key = session["session_key"]
    laps = client.get("laps", session_key=key)
    if not laps:
        return [], {}
    acronyms = driver_acronyms(client.get("drivers", session_key=key))
    bests = qualifying_bests(acronyms, laps, client.get("race_control", session_key=key))
    return sorted(set(acronyms.values())), bests


def message_drivers(message: dict, acronyms: dict[int, str]) -> list[str]:
    """Abbreviations of the drivers a race control message names, in order, once each."""
    found = [code for _, code in DRIVER_IN_TEXT.findall(message.get("message") or "")]
    number = message.get("driver_number")
    if number is not None and number in acronyms:
        found.append(acronyms[number])
    return list(dict.fromkeys(found))


def race_control_rows(race_control: list[dict], acronyms: dict[int, str]) -> list[dict]:
    """A race's race control messages in the shape `write_race_conditions` takes."""
    return [
        {
            "at": _timestamp(m["date"]),
            "lap": m.get("lap_number"),
            "category": m.get("category"),
            "flag": m.get("flag"),
            "scope": m.get("scope"),
            "sector": m.get("sector"),
            "message": m.get("message"),
            "drivers": message_drivers(m, acronyms),
        }
        for m in race_control
        if m.get("date")
    ]


def lap_starts(laps: list[dict]) -> list[tuple[datetime, int]]:
    """Each lap number with the earliest moment any driver started it, in time order."""
    earliest: dict[int, datetime] = {}
    for lap in laps:
        if lap.get("lap_number") is None or not lap.get("date_start"):
            continue
        start = _timestamp(lap["date_start"])
        number = lap["lap_number"]
        if number not in earliest or start < earliest[number]:
            earliest[number] = start
    return sorted((start, number) for number, start in earliest.items())


def weather_rows(weather: list[dict], starts: list[tuple[datetime, int]]) -> list[dict]:
    """Weather samples in the shape `write_race_conditions` takes, each on the lap under way."""
    times = [t for t, _ in starts]
    rows = []
    for sample in weather:
        if not sample.get("date"):
            continue
        at = _timestamp(sample["date"])
        i = bisect.bisect_right(times, at) - 1
        rows.append(
            {
                "at": at,
                "lap": starts[i][1] if i >= 0 else None,
                "air_c": sample.get("air_temperature"),
                "track_c": sample.get("track_temperature"),
                "humidity": sample.get("humidity"),
                "pressure": sample.get("pressure"),
                "wind_speed": sample.get("wind_speed"),
                "wind_direction": sample.get("wind_direction"),
                "rainfall": bool(sample.get("rainfall")),
            }
        )
    return rows


def fetch_race_conditions(
    client: OpenF1Client, year: int, race_date: date
) -> tuple[list[str], dict]:
    """(driver abbreviations, messages and weather) for one race; empty when OpenF1 has none yet."""
    session = find_session(client.sessions(year), race_date, SESSION_RACE)
    if session is None:
        return [], {}
    key = session["session_key"]
    race_control = client.get("race_control", session_key=key)
    if not race_control:
        return [], {}
    acronyms = driver_acronyms(client.get("drivers", session_key=key))
    laps = client.get("laps", session_key=key)
    if not laps:
        return [], {}
    starts = lap_starts(laps)
    data = {
        "messages": race_control_rows(race_control, acronyms),
        "weather": weather_rows(client.get("weather", session_key=key), starts),
    }
    return sorted(set(acronyms.values())), data

"""What a race's weather and race control messages add up to.

Pure functions over plain dicts (the column names of `race_control_messages`
and `race_weather`), so the rules can be tested without a database. The rules
are in `docs/adr/0022-race-conditions.md`.
"""

from collections import defaultdict
from datetime import datetime

WET_COMPOUNDS = {"INTERMEDIATE", "WET"}


def _closing_lap(lap: int, start: int) -> int:
    return max(lap, start)


def periods(messages: list[dict], last_lap: int) -> list[dict]:
    """Safety car, virtual safety car and red flag periods as inclusive lap ranges."""
    ordered = sorted(messages, key=lambda m: m["at"])
    found: list[dict] = []
    open_: dict[str, int] = {}

    def close(kind: str, lap: int) -> None:
        start = open_.pop(kind)
        found.append({"kind": kind, "startLap": start, "endLap": _closing_lap(lap, start)})

    for m in ordered:
        lap = m.get("lap")
        if lap is None:
            continue
        text = m.get("message") or ""
        if text.startswith("VIRTUAL SAFETY CAR DEPLOYED"):
            open_.setdefault("vsc", lap)
        elif text.startswith("VIRTUAL SAFETY CAR ENDING") and "vsc" in open_:
            close("vsc", lap)
        elif text.startswith("SAFETY CAR DEPLOYED"):
            if "vsc" in open_:
                close("vsc", lap - 1)
            open_.setdefault("sc", lap)
        elif text.startswith("SAFETY CAR IN THIS LAP") and "sc" in open_:
            close("sc", lap)
        elif m.get("flag") == "RED" and "red" not in open_:
            for kind in ("sc", "vsc"):
                if kind in open_:
                    close(kind, lap - 1)
            open_["red"] = lap
        elif text.startswith("SESSION STARTED") and "red" in open_:
            close("red", lap - 1)

    for kind in list(open_):
        close(kind, last_lap)
    return sorted(found, key=lambda p: (p["startLap"], p["endLap"]))


def message_kind(m: dict) -> str | None:
    """The kind of key message this is, or None when it is not one worth showing."""
    text = m.get("message") or ""
    if m.get("category") == "SafetyCar":
        return "safety_car"
    if m.get("flag") == "RED":
        return "red_flag"
    if m.get("flag") == "CHEQUERED":
        return "chequered"
    if "NO FURTHER" in text or "NO INVESTIGATION" in text:
        return "no_action"
    if text.startswith("FIA STEWARDS:"):
        if "PENALTY SERVED" in text:
            return None
        if "PENALTY" in text or "BLACK FLAG" in text or "REPRIMAND" in text:
            return "penalty"
    if "UNDER INVESTIGATION" in text or "WILL BE INVESTIGATED" in text:
        return "investigation"
    if "INCIDENT" in text and "NOTED" in text:
        return "incident"
    return None


def _mean(values: list[float]) -> float | None:
    return sum(values) / len(values) if values else None


def weather_summary(samples: list[dict], chequered_at: datetime | None) -> dict | None:
    """Ranges and the per-lap series over the race itself, lap 1 to the chequered flag."""
    inside = [
        s
        for s in samples
        if s.get("lap") is not None and (chequered_at is None or s["at"] <= chequered_at)
    ]
    if not inside:
        return None

    def values(key: str) -> list[float]:
        return [s[key] for s in inside if s.get(key) is not None]

    air, track = values("air_c"), values("track_c")
    humidity, wind = values("humidity"), values("wind_speed")

    by_lap: dict[int, list[dict]] = defaultdict(list)
    for s in inside:
        by_lap[s["lap"]].append(s)

    def rounded(value: float | None) -> float | None:
        return None if value is None else round(value, 1)

    def lap_mean(group: list[dict], key: str) -> float | None:
        return rounded(_mean([s[key] for s in group if s.get(key) is not None]))

    return {
        "airMin": rounded(min(air)) if air else None,
        "airMax": rounded(max(air)) if air else None,
        "trackMin": rounded(min(track)) if track else None,
        "trackMax": rounded(max(track)) if track else None,
        "humidityAvg": rounded(_mean(humidity)),
        "windMax": rounded(max(wind)) if wind else None,
        "rainLaps": sorted(
            lap for lap, group in by_lap.items() if any(s["rainfall"] for s in group)
        ),
        "byLap": [
            {
                "lap": lap,
                "air": lap_mean(group, "air_c"),
                "track": lap_mean(group, "track_c"),
                "rainfall": any(s["rainfall"] for s in group),
            }
            for lap, group in sorted(by_lap.items())
        ],
    }


def is_wet(compounds: set[str]) -> bool | None:
    """Whether the race was run on wet-weather tyres, None when no tyre data exists."""
    if not compounds:
        return None
    return bool(compounds & WET_COMPOUNDS)

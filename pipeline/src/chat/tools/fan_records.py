from __future__ import annotations

from pydantic import BaseModel, ConfigDict
from sqlalchemy.orm import Session

from src.api.routers.fan_records import FanRecord, get_fan_record
from src.chat.tools.registry import Tool, driver_name, register

MAX_FAN_ROWS = 15


class FanRecordsArgs(BaseModel):
    model_config = ConfigDict(extra="forbid")
    record: FanRecord
    limit: int


def _race(ref: dict) -> dict:
    return {
        "name": f"{ref['year']} {ref['name']}",
        "href": f"/seasons/{ref['year']}/races/{ref['round']}",
    }


def _row(row: dict, fmt: str) -> dict:
    out: dict = {"name": driver_name(row["driver"]), "href": f"/drivers/{row['driver']['ref']}"}
    for key, value in row.items():
        if key in ("firstRace", "lastRace", "race"):
            out[key] = _race(value)
        elif key == "value":
            out[key] = f"{value} years {row['days']} days" if fmt == "age" else round(value, 4)
        elif key not in ("driver", "days"):
            out[key] = value
    return out


def _run(db: Session, args: FanRecordsArgs) -> dict:
    limit = max(1, min(args.limit, MAX_FAN_ROWS))
    out = get_fan_record(record=args.record, limit=limit, db=db)
    return {
        "record": args.record,
        "label": out["label"],
        "href": f"/records/drivers/{args.record}",
        "notes": out["notes"],
        "rows": [_row(r, out["format"]) for r in out["data"]],
        "longestStillRunning": [_row(r, out["format"]) for r in out["running"]],
        "noRecordedWinner": [_row(r, out["format"]) for r in out["omitted"]],
    }


register(
    Tool(
        name="get_fan_records",
        description=(
            "All-time driver rankings get_records cannot give: podiums without a win, starts "
            "before a first win, longest winning, podium and points streaks, youngest and oldest "
            "race winners, and the share of poles won from. Read notes before wording an answer. "
            "noRecordedWinner lists drivers left out because they shared a car in a race whose "
            "winner the data lacks; mention them when they would change the answer. limit is "
            "1-15."
        ),
        args=FanRecordsArgs,
        run=_run,
        label=lambda a: a.record.replace("-", " "),
    )
)

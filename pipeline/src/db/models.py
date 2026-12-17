import uuid
from datetime import datetime

from sqlalchemy import (
    BigInteger,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    Time,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from src.db.database import Base


def new_uuid() -> str:
    return str(uuid.uuid4())


class Season(Base):
    __tablename__ = "seasons"

    year: Mapped[int] = mapped_column(Integer, primary_key=True)

    races: Mapped[list["Race"]] = relationship(back_populates="season")


class Circuit(Base):
    __tablename__ = "circuits"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    ref: Mapped[str] = mapped_column(String, unique=True, index=True)
    name: Mapped[str] = mapped_column(String)
    location: Mapped[str | None] = mapped_column(String)
    country: Mapped[str | None] = mapped_column(String)
    country_code: Mapped[str | None] = mapped_column(String(2))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    altitude: Mapped[int | None] = mapped_column(Integer)

    races: Mapped[list["Race"]] = relationship(back_populates="circuit")
    layouts: Mapped[list["CircuitLayout"]] = relationship(
        back_populates="circuit", order_by="CircuitLayout.layout_number"
    )


class CircuitLayout(Base):
    __tablename__ = "circuit_layouts"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    circuit_id: Mapped[str] = mapped_column(ForeignKey("circuits.id"), index=True)
    layout_number: Mapped[int] = mapped_column(Integer)
    svg_id: Mapped[str] = mapped_column(String)
    seasons_active: Mapped[str] = mapped_column(String)

    circuit: Mapped["Circuit"] = relationship(back_populates="layouts")


class Driver(Base):
    __tablename__ = "drivers"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    ref: Mapped[str] = mapped_column(String, unique=True, index=True)
    number: Mapped[int | None] = mapped_column(Integer)
    code: Mapped[str | None] = mapped_column(String(3))
    first_name: Mapped[str] = mapped_column(String)
    last_name: Mapped[str] = mapped_column(String)
    date_of_birth: Mapped[str | None] = mapped_column(Date)
    nationality: Mapped[str | None] = mapped_column(String)
    country_code: Mapped[str | None] = mapped_column(String(2))


class Constructor(Base):
    __tablename__ = "constructors"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    ref: Mapped[str] = mapped_column(String, unique=True, index=True)
    name: Mapped[str] = mapped_column(String)
    nationality: Mapped[str | None] = mapped_column(String)
    country_code: Mapped[str | None] = mapped_column(String(2))
    color: Mapped[str | None] = mapped_column(String(7))


class ConstructorLineage(Base):
    """One constructor's place in a chain of renames and takeovers.

    f1db treats a team that rebrands as a new constructor and keeps the old id
    for the seasons it raced under, so Tyrrell, BAR, Honda, Brawn and Mercedes
    are five rows describing one continuous entry. Its `chronology` field spells
    those chains out, and every member of a chain carries the whole thing — so
    one row here per (chain, member), keyed by `lineage_ref`, which is the id of
    the chain's first member and therefore stable as long as the chain's history
    is.

    A chain is a lineage of *entries*, not a claim that the teams are the same
    outfit: Red Bull is the far end of Stewart's chain and has nothing in common
    with it. Present it as a timeline, and never quietly merge one member's
    record into another's.

    A constructor can hold more than one slot in its own chain — Sauber raced as
    itself, became BMW Sauber, and went back to Sauber before becoming Audi — so
    the unique key is the slot, not the constructor.
    """

    __tablename__ = "constructor_lineages"
    __table_args__ = (UniqueConstraint("lineage_ref", "position"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    lineage_ref: Mapped[str] = mapped_column(String, index=True)
    constructor_id: Mapped[str] = mapped_column(ForeignKey("constructors.id"), index=True)
    position: Mapped[int] = mapped_column(Integer)
    year_from: Mapped[int] = mapped_column(Integer)
    year_to: Mapped[int | None] = mapped_column(Integer)

    constructor: Mapped["Constructor"] = relationship()


class Status(Base):
    __tablename__ = "statuses"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    description: Mapped[str] = mapped_column(String)


class Race(Base):
    __tablename__ = "races"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    season_year: Mapped[int] = mapped_column(ForeignKey("seasons.year"), index=True)
    round: Mapped[int] = mapped_column(Integer)
    name: Mapped[str] = mapped_column(String)
    circuit_id: Mapped[str] = mapped_column(ForeignKey("circuits.id"), index=True)
    date: Mapped[str | None] = mapped_column(Date)
    time: Mapped[str | None] = mapped_column(Time)

    drivers_title_decider: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )
    constructors_title_decider: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=false()
    )

    fp1_at: Mapped[datetime | None] = mapped_column(DateTime)
    fp2_at: Mapped[datetime | None] = mapped_column(DateTime)
    fp3_at: Mapped[datetime | None] = mapped_column(DateTime)
    qualifying_at: Mapped[datetime | None] = mapped_column(DateTime)
    sprint_qualifying_at: Mapped[datetime | None] = mapped_column(DateTime)
    sprint_race_at: Mapped[datetime | None] = mapped_column(DateTime)

    fastest_lap_driver_id: Mapped[str | None] = mapped_column(ForeignKey("drivers.id"))
    fastest_lap_constructor_id: Mapped[str | None] = mapped_column(ForeignKey("constructors.id"))
    fastest_lap_number: Mapped[int | None] = mapped_column(Integer)
    fastest_lap_time: Mapped[str | None] = mapped_column(String)
    fastest_lap_time_ms: Mapped[int | None] = mapped_column(BigInteger)
    fastest_lap_speed: Mapped[str | None] = mapped_column(String)

    best_quali_s1_driver_id: Mapped[str | None] = mapped_column(ForeignKey("drivers.id"))
    best_quali_s1_ms: Mapped[int | None] = mapped_column(BigInteger)
    best_quali_s2_driver_id: Mapped[str | None] = mapped_column(ForeignKey("drivers.id"))
    best_quali_s2_ms: Mapped[int | None] = mapped_column(BigInteger)
    best_quali_s3_driver_id: Mapped[str | None] = mapped_column(ForeignKey("drivers.id"))
    best_quali_s3_ms: Mapped[int | None] = mapped_column(BigInteger)

    season: Mapped["Season"] = relationship(back_populates="races")
    circuit: Mapped["Circuit"] = relationship(back_populates="races")
    results: Mapped[list["RaceResult"]] = relationship(back_populates="race")
    qualifying_results: Mapped[list["QualifyingResult"]] = relationship(back_populates="race")
    pit_stops: Mapped[list["PitStop"]] = relationship(back_populates="race")
    fastest_lap_driver: Mapped["Driver | None"] = relationship(
        foreign_keys=[fastest_lap_driver_id],
    )
    fastest_lap_constructor: Mapped["Constructor | None"] = relationship(
        foreign_keys=[fastest_lap_constructor_id],
    )
    best_quali_s1_driver: Mapped["Driver | None"] = relationship(
        foreign_keys=[best_quali_s1_driver_id],
    )
    best_quali_s2_driver: Mapped["Driver | None"] = relationship(
        foreign_keys=[best_quali_s2_driver_id],
    )
    best_quali_s3_driver: Mapped["Driver | None"] = relationship(
        foreign_keys=[best_quali_s3_driver_id],
    )


class RaceResult(Base):
    __tablename__ = "race_results"
    __table_args__ = (UniqueConstraint("race_id", "driver_id"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    race_id: Mapped[str] = mapped_column(ForeignKey("races.id"), index=True)
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"), index=True)
    constructor_id: Mapped[str] = mapped_column(ForeignKey("constructors.id"), index=True)
    number: Mapped[int | None] = mapped_column(Integer)
    grid: Mapped[int | None] = mapped_column(Integer)
    position: Mapped[int | None] = mapped_column(Integer, index=True)
    position_text: Mapped[str | None] = mapped_column(String)
    points: Mapped[float] = mapped_column(Float, default=0)
    laps: Mapped[int | None] = mapped_column(Integer)
    time_text: Mapped[str | None] = mapped_column(String)
    time_millis: Mapped[int | None] = mapped_column(BigInteger)
    fastest_lap: Mapped[int | None] = mapped_column(Integer)
    fastest_lap_time: Mapped[str | None] = mapped_column(String)
    fastest_lap_speed: Mapped[str | None] = mapped_column(String)
    status_id: Mapped[int | None] = mapped_column(ForeignKey("statuses.id"))

    race: Mapped["Race"] = relationship(back_populates="results")
    driver: Mapped["Driver"] = relationship()
    constructor: Mapped["Constructor"] = relationship()
    status: Mapped["Status | None"] = relationship()


class QualifyingResult(Base):
    __tablename__ = "qualifying_results"
    __table_args__ = (UniqueConstraint("race_id", "driver_id"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    race_id: Mapped[str] = mapped_column(ForeignKey("races.id"), index=True)
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"), index=True)
    constructor_id: Mapped[str] = mapped_column(ForeignKey("constructors.id"))
    number: Mapped[int | None] = mapped_column(Integer)
    position: Mapped[int | None] = mapped_column(Integer, index=True)
    q1: Mapped[str | None] = mapped_column(String)
    q2: Mapped[str | None] = mapped_column(String)
    q3: Mapped[str | None] = mapped_column(String)
    q1_s1_ms: Mapped[int | None] = mapped_column(BigInteger)
    q1_s2_ms: Mapped[int | None] = mapped_column(BigInteger)
    q1_s3_ms: Mapped[int | None] = mapped_column(BigInteger)
    q2_s1_ms: Mapped[int | None] = mapped_column(BigInteger)
    q2_s2_ms: Mapped[int | None] = mapped_column(BigInteger)
    q2_s3_ms: Mapped[int | None] = mapped_column(BigInteger)
    q3_s1_ms: Mapped[int | None] = mapped_column(BigInteger)
    q3_s2_ms: Mapped[int | None] = mapped_column(BigInteger)
    q3_s3_ms: Mapped[int | None] = mapped_column(BigInteger)

    race: Mapped["Race"] = relationship(back_populates="qualifying_results")
    driver: Mapped["Driver"] = relationship()
    constructor: Mapped["Constructor"] = relationship()


class DriverStanding(Base):
    __tablename__ = "driver_standings"
    __table_args__ = (UniqueConstraint("race_id", "driver_id"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    race_id: Mapped[str] = mapped_column(ForeignKey("races.id"), index=True)
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"), index=True)
    points: Mapped[float] = mapped_column(Float, default=0)
    position: Mapped[int | None] = mapped_column(Integer, index=True)
    wins: Mapped[int] = mapped_column(Integer, default=0)

    race: Mapped["Race"] = relationship()
    driver: Mapped["Driver"] = relationship()


class ConstructorStanding(Base):
    __tablename__ = "constructor_standings"
    __table_args__ = (UniqueConstraint("race_id", "constructor_id"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    race_id: Mapped[str] = mapped_column(ForeignKey("races.id"), index=True)
    constructor_id: Mapped[str] = mapped_column(ForeignKey("constructors.id"), index=True)
    points: Mapped[float] = mapped_column(Float, default=0)
    position: Mapped[int | None] = mapped_column(Integer, index=True)
    wins: Mapped[int] = mapped_column(Integer, default=0)

    race: Mapped["Race"] = relationship()
    constructor: Mapped["Constructor"] = relationship()


class PitStop(Base):
    __tablename__ = "pit_stops"
    __table_args__ = (UniqueConstraint("race_id", "driver_id", "stop_number"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    race_id: Mapped[str] = mapped_column(ForeignKey("races.id"), index=True)
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"), index=True)
    stop_number: Mapped[int] = mapped_column(Integer)
    lap: Mapped[int] = mapped_column(Integer)
    duration_ms: Mapped[int | None] = mapped_column(BigInteger)

    race: Mapped["Race"] = relationship(back_populates="pit_stops")
    driver: Mapped["Driver"] = relationship()


class LapTime(Base):
    __tablename__ = "lap_times"
    __table_args__ = (UniqueConstraint("race_id", "driver_id", "lap_number"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    race_id: Mapped[str] = mapped_column(ForeignKey("races.id"), index=True)
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"), index=True)
    lap_number: Mapped[int] = mapped_column(Integer)
    position: Mapped[int | None] = mapped_column(Integer)
    time_millis: Mapped[int | None] = mapped_column(BigInteger)
    sector1_ms: Mapped[int | None] = mapped_column(BigInteger)
    sector2_ms: Mapped[int | None] = mapped_column(BigInteger)
    sector3_ms: Mapped[int | None] = mapped_column(BigInteger)
    compound: Mapped[str | None] = mapped_column(String)
    stint: Mapped[int | None] = mapped_column(Integer)
    tyre_life: Mapped[int | None] = mapped_column(Integer)

    race: Mapped["Race"] = relationship()
    driver: Mapped["Driver"] = relationship()


race_control_message_drivers = Table(
    "race_control_message_drivers",
    Base.metadata,
    Column(
        "message_id",
        ForeignKey("race_control_messages.id", ondelete="CASCADE"),
        primary_key=True,
    ),
    Column("driver_id", ForeignKey("drivers.id"), primary_key=True),
)


class RaceControlMessage(Base):
    __tablename__ = "race_control_messages"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    race_id: Mapped[str] = mapped_column(ForeignKey("races.id"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    lap: Mapped[int | None] = mapped_column(Integer)
    category: Mapped[str] = mapped_column(String)
    flag: Mapped[str | None] = mapped_column(String)
    scope: Mapped[str | None] = mapped_column(String)
    sector: Mapped[int | None] = mapped_column(Integer)
    message: Mapped[str] = mapped_column(Text)

    race: Mapped["Race"] = relationship()
    drivers: Mapped[list["Driver"]] = relationship(secondary=race_control_message_drivers)


class RaceWeather(Base):
    __tablename__ = "race_weather"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    race_id: Mapped[str] = mapped_column(ForeignKey("races.id"), index=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    lap: Mapped[int | None] = mapped_column(Integer)
    air_c: Mapped[float | None] = mapped_column(Float)
    track_c: Mapped[float | None] = mapped_column(Float)
    humidity: Mapped[float | None] = mapped_column(Float)
    pressure: Mapped[float | None] = mapped_column(Float)
    wind_speed: Mapped[float | None] = mapped_column(Float)
    wind_direction: Mapped[int | None] = mapped_column(Integer)
    rainfall: Mapped[bool] = mapped_column(Boolean, default=False)

    race: Mapped["Race"] = relationship()


class SprintResult(Base):
    __tablename__ = "sprint_results"
    __table_args__ = (UniqueConstraint("race_id", "driver_id"),)

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    race_id: Mapped[str] = mapped_column(ForeignKey("races.id"), index=True)
    driver_id: Mapped[str] = mapped_column(ForeignKey("drivers.id"), index=True)
    constructor_id: Mapped[str] = mapped_column(ForeignKey("constructors.id"))
    number: Mapped[int | None] = mapped_column(Integer)
    grid: Mapped[int | None] = mapped_column(Integer)
    position: Mapped[int | None] = mapped_column(Integer)
    position_text: Mapped[str | None] = mapped_column(String)
    points: Mapped[float] = mapped_column(Float, default=0)
    laps: Mapped[int | None] = mapped_column(Integer)
    time_text: Mapped[str | None] = mapped_column(String)
    status_id: Mapped[int | None] = mapped_column(ForeignKey("statuses.id"))

    race: Mapped["Race"] = relationship()
    driver: Mapped["Driver"] = relationship()
    constructor: Mapped["Constructor"] = relationship()
    status: Mapped["Status | None"] = relationship()


class IngestRun(Base):
    """One row per ingest attempt, so a quiet week reads differently from a broken one.

    Nothing else in the schema records that an ingest *happened*. The f1db
    ingestors upsert, so a successful run during a mid-season break writes no
    new rows and leaves the database byte-identical — indistinguishable from a
    workflow that silently stopped firing. Derived data cannot answer "did
    Monday's ingest run?", so the run itself is the record.

    `finished_at` stays NULL while a run is in flight, which is also what a run
    killed mid-flight leaves behind: a `running` row that never got an outcome
    is a crash, not a success.

    `error` is for whoever opens a psql prompt on the box. It is deliberately
    *not* served by the API — a SQLAlchemy exception string can carry the SQL it
    failed on, and a driver-level connection error can carry the DSN, password
    and all. The public status endpoint reports that a run failed and when, and
    stops there.
    """

    __tablename__ = "ingest_runs"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    target: Mapped[str] = mapped_column(String)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String)
    rows_written: Mapped[int | None] = mapped_column(Integer)
    f1db_version: Mapped[str | None] = mapped_column(String)
    error: Mapped[str | None] = mapped_column(Text)


Index("ix_ingest_runs_started_at_desc", IngestRun.started_at.desc())


class ChatUsage(Base):
    """One row per Race Engineer request: the ledger, the budget and the rate counter.

    It is the only thing the server keeps about a chat request, and it holds
    *no content*: never the question, the answer, a path, a raw IP or an error
    message. What is here is the model, the token counts, the cost, how many
    tools ran, how the request ended and a per-day salted hash of the caller.
    The hash rotates daily, so a row cannot be followed from one day to the
    next, and the IP cannot be recovered from it.

    Refused requests (`budget`, `rate_limited`) are rows too, with zero cost:
    the per-IP limits count requests, not spend, and a caller hammering a
    closed gate must keep counting against their own limit.
    """

    __tablename__ = "chat_usage"

    id: Mapped[str] = mapped_column(String, primary_key=True, default=new_uuid)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), index=True)
    model: Mapped[str] = mapped_column(String)
    provider: Mapped[str] = mapped_column(String, default="anthropic")
    input_tokens: Mapped[int] = mapped_column(Integer, default=0)
    output_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cache_write_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cache_read_tokens: Mapped[int] = mapped_column(Integer, default=0)
    cost_usd: Mapped[float] = mapped_column(Float, default=0.0)
    tool_calls: Mapped[int] = mapped_column(Integer, default=0)
    outcome: Mapped[str] = mapped_column(String)
    ip_hash: Mapped[str] = mapped_column(String)
    thumbs: Mapped[int | None] = mapped_column(Integer)


Index("ix_chat_usage_ip_hash_created_at", ChatUsage.ip_hash, ChatUsage.created_at)

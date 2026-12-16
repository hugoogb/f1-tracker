# 0014 — API queries

Query semantics in the FastAPI routers and `src/db/queries.py`.

### Interactive API docs are off by default

Where: `pipeline/src/api/main.py` — `app` construction

The OpenAPI docs advertise the full schema of a public read-only API, so they are served only when FASTAPI_DEBUG is on.

### Teammate filter with no shared team

Where: `pipeline/src/api/routers/compare.py` — driver comparison

Under the teammate filter only races in a shared team count, so two drivers who never shared a team get no head-to-head at all rather than falling back to all races.

### Constructor lineage lookup tolerates several slots

Where: `pipeline/src/api/routers/constructors.py` — lineage lookup

A constructor can hold several slots in its own chain and all name the same lineage, so the lookup takes `.first()` instead of `.scalar_one()`.

### Lineage stats are grouped per season and scoped to a stint

Where: `pipeline/src/api/routers/constructors.py` — lineage members

Results for every member are read in one grouped pass, grouped by season as well as constructor, because a stint is a span of years: Sauber's two spells either side of BMW are separate slots and crediting each with the whole record would double count.

### Ops status uses the latest raced round

Where: `pipeline/src/api/routers/ops.py` — status coverage

The most recent round that has been raced is used, not the last round on the calendar, because mid-season the calendar runs months ahead.

### Large table counts are estimates

Where: `pipeline/src/api/routers/ops.py` — row counts

Tables such as lap_times use the planner's estimate instead of COUNT(*): Postgres has no cached row count, so an exact count is a sequential scan, roughly 1,440 a day behind the 60-second cache on the shared cluster. Where the estimate is unavailable (non-Postgres test database, or no permission on pg_class) the count falls back to COUNT(*).

### Ops reads roll back after a failed statement

Where: `pipeline/src/api/routers/ops.py` — status handlers

A failed statement leaves the session unusable; the request has written nothing, so it rolls back, which keeps later reads working.

### Records explorer is a separate endpoint

Where: `pipeline/src/api/routers/records.py` — records explorer

The explorer slices the same data by era, category and nationality but is its own endpoint rather than parameters on /records, because the curated page is cached, indexed landing content and must keep returning the same shape.

### A start excludes entries that never took it

Where: `pipeline/src/db/queries.py` — `NOT_STARTED_TEXTS`, `started_race`

`race_results` also holds entries that did not qualify, did not start or were excluded, and counting rows gave Tarquini 78 starts instead of 38. Every number shown as starts, races or entries goes through `started_race()`, including the SQL of the materialized views, which is compiled from it. A season in which a driver only failed to qualify keeps its row with 0 races, because the entry happened. A constructor's `races` per season counts races, not cars. A head-to-head counts only races both drivers started.

### Averages rank best first and their floor counts results

Where: `pipeline/src/api/routers/records.py` — `_AVERAGE_CATEGORIES`, `_default_floor`

Average finish uses classified results only, so it flatters a driver who retired often: every row carries `sample`, the number of results behind it, and `min_starts` applies to that number rather than to starts. The default floor for averages and rates is 20, or half the races in the range when that is lower, because a fixed 20 left a single season with no table.

### Races led is missing before 2018, never zero

Where: `pipeline/src/api/routers/records.py` — `_lap_data_coverage`, `_races_led_note`

It needs `lap_times.position`, which exists from 2018 and stops wherever Fast-F1 was last imported. The response carries the coverage, and a competitor asked for by `ref` gets a null value when none of their races has lap data. It has no landing page because an all-time ranking would be a ranking since 2018.

### The explorer answers for one competitor

Where: `pipeline/src/api/routers/records.py` — `ref`

`ref` returns one row with its real rank in the filtered ranking, so the Race Engineer can answer about a name outside the top 25. The row ignores the floor and nationality filters and then has a null rank, because "unranked, 10.69 from 13 finishes" is an answer and an empty table is not.

### Season compare walks only rounds actually run

Where: `pipeline/src/api/routers/season_compare.py` — round selection

A season in progress lists its remaining rounds; comparing those would draw both lines flat to December, so only rounds run are used.

### Pole is the qualifying result, not the grid

Where: `pipeline/src/api/routers/season_compare.py` — pole counting

Pole comes from the qualifying result because a grid penalty moves the grid and not the pole; only races with no qualifying data fall back to the grid.

### Season existence is keyed on the season row

Where: `pipeline/src/api/routers/seasons.py` — season detail

The 404 check uses the season row, not its races: a just-ingested season can have no races yet and still exists, and a 200 for /seasons/1900 would make it an indexable page.

### Constructor per driver uses the latest standings table

Where: `pipeline/src/api/routers/seasons.py` — season results lookup

Rows are ordered by the latest table that exists, because in a running season the calendar's last round has no table yet. Results are walked in round order so that a driver's constructor is the one they raced for last.

### Progression colours come from race rows

Where: `pipeline/src/api/routers/standings.py` — progression

Each line's constructor (and so its colour) comes from the race rows, not the last scheduled race, which would leave every driver colourless mid-season while that race has not been run.

### Tied main constructor goes to the season-end team

Where: `pipeline/src/db/queries.py` — `main_constructors`

When a driver raced for two teams equally often in a season, the team they finished the season with is the main one.

### Fan records are computed in Python from one pass over the starts

Where: `pipeline/src/api/routers/fan_records.py` — `_load`

Streaks need every start in order, and the other rankings are cheap once those are in memory, so all of them share one query of about 25,000 rows (under 0.1 s) instead of a window-function query each. They are not explore categories because they take no era, nationality or minimum-starts filter and their rows carry races, not only a value.

### Streaks count races started

Where: `pipeline/src/api/routers/fan_records.py` — `_streaks`

A race a driver did not start is skipped, so it neither breaks a streak nor adds to it, and the row reports how many were skipped. This is the convention behind Ascari's nine straight wins, which step over the 1953 Indianapolis 500. It makes Hamilton's points streak 54 where 48 is often quoted, because the usual figure stops at the 2020 Sakhir Grand Prix Hamilton missed. Points streaks use Grand Prix points only. Each driver has one row, their longest streak, the latest one on a tie. A streak is active when it reaches the driver's latest start and that start is in the latest season with results, so a driver who retired on a streak is not shown as still on one and one missing a race through injury is.

### A possible shared win is omitted, not guessed

Where: `pipeline/src/api/routers/fan_records.py` — `RaceLog.unrecorded_wins`

Two races have no P1 row (France 1951, Britain 1957), both won in shared cars. Drivers who carry the same car number in such a race may be its winners, so a ranking their win would change leaves them out and returns them in `omitted` for the page to name. Without this Fagioli, the oldest winner, would be published as winless, and Brooks's first win would be dated a year late. The race and drivers are found from the data rather than listed, so the omission ends by itself once the ingest stores the winners. A shared result lost in a race that does have a winner (Fangio, Argentina 1956) cannot be detected, which is why the affected pages carry the shared-car note.

### Pole conversion leaves out races with no recorded winner

Where: `pipeline/src/api/routers/fan_records.py` — `_pole_conversion`

A pole at a race with no P1 row can be counted neither way, so it is not in the denominator. A pole whose driver then did not start counts as not converted. Ten poles is the floor, which keeps about forty drivers and stops a driver with one pole and one win from leading.

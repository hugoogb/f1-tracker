# F1 Tracker Pipeline

Python data pipeline and REST API for the F1 Tracker project.

## Overview

This module handles:
1. **Data Ingestion** — Loading f1db (1950-present) and OpenF1 (session timing, 2023+) into PostgreSQL
2. **REST API** — Serving processed data to the Next.js frontend via FastAPI

## Setup

```bash
# Install dependencies
uv sync

# Start PostgreSQL (from repo root)
docker compose -f docker/docker-compose.yml up -d

# Run migrations
uv run alembic upgrade head

# Seed the database (or restore from backup: ../scripts/db-restore.sh)
uv run python scripts/seed.py

# Start the API server
uv run uvicorn src.api.main:app --reload --port 8000
```

## Project Structure

```
pipeline/
├── src/
│   ├── api/
│   │   ├── main.py            # FastAPI app + CORS + CSP middleware
│   │   ├── routers/           # One module per resource
│   │   ├── constants.py       # Shared magic numbers (page sizes, limits)
│   │   ├── serializers.py     # Reusable driver/constructor dict builders
│   │   └── pagination.py      # Generic paginator helper
│   ├── db/
│   │   ├── models.py          # SQLAlchemy 2 models
│   │   ├── queries.py         # Reusable query helpers
│   │   └── database.py        # Engine, session, Base
│   ├── ingestion/             # f1db + OpenF1 data pipeline
│   │   ├── openf1.py          # OpenF1 → lap rows (no DB)
│   │   └── lap_targets.py     # find_targets(): races still missing lap data
│   └── chat/                  # The Race Engineer (tool loop over the routers)
├── tests/                     # pytest suite
├── scripts/                   # seed.py, lap_backlog.py, validate, calendar gate, cache purge
├── alembic/                   # Database migrations
└── pyproject.toml             # Dependencies + ruff/pytest config
```

## Data Sources

- **f1db** ([CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)): the dataset — seasons,
  races, circuits and layouts, drivers, constructors, results, qualifying, sprint, pit stops and
  official standings, 1950 to present. Ingested from one versioned release download per run
  (`src/ingestion/f1db.py`); pin `F1DB_VERSION` for reproducible seeds.
- **OpenF1** ([CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/)): lap-by-lap
  times, sector times and tyre compound/stint data from 2023, which f1db does not carry
  (`seed.py --openf1`, run weekly on the VPS). See [../docs/DEPLOYMENT.md](../docs/DEPLOYMENT.md).
- **Fast-F1** (MIT): supplied the same data for 2018 to late 2026. It is no longer fetched — it
  needs an F1 TV account and refuses datacentre IPs — and its 2018-2022 rows exist only in
  production and the seed dump.

See [../ATTRIBUTIONS.md](../ATTRIBUTIONS.md).

## API Endpoints

The endpoint list lives in one place, the *Backend Endpoints* section of
[../CLAUDE.md](../CLAUDE.md#backend-endpoints). Full interactive docs at
http://localhost:8000/docs when the server is running.

## Testing

```bash
# Run all tests
uv run pytest -v

# Run a specific test file
uv run pytest tests/test_races.py -v
```

Tests cover the routers, the chat tool loop, the f1db transform helpers and the lap data path (OpenF1 parsing, writers, `find_targets()`). They use SQLite in-memory with `StaticPool` and two fixtures:
- `seed_data` — minimal: 1 season, 1 driver, 1 constructor, 1 circuit
- `race_seed_data` — extended: adds race, results, qualifying, standings, pit stop, 2nd driver/constructor

## Linting

```bash
# Check
uv run ruff check .
uv run ruff format --check .

# Auto-fix
uv run ruff check --fix .
uv run ruff format .
```

## Database Migrations

```bash
# Generate a new migration after model changes
uv run alembic revision --autogenerate -m "description"

# Apply migrations
uv run alembic upgrade head

# Downgrade one revision
uv run alembic downgrade -1
```

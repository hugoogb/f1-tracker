# 0018 — Pipeline scripts

The CLIs under `pipeline/scripts/`.

### Seed restore is delegated to db-restore.sh

Where: `pipeline/scripts/seed.py` — `restore_backup`

Restore shells out to db-restore.sh instead of piping the dump into psql. Backups are full dumps (schema, data, Alembic stamp, views), so the order of restore and `alembic upgrade head` depends on the dump's flavour and that decision lives in one place.

### A failed seed restore is non-fatal

Where: `pipeline/scripts/seed.py` — `restore_backup`

A failed restore logs a warning and the ingest continues. db-restore.sh loads the dump with --single-transaction, so a failure leaves the database as it was, and the ingest upserts either way.

### Seed backup runs after an interrupt

Where: `pipeline/scripts/seed.py` — `main`

The backup step sits outside the try/except that catches an interrupt, so an interrupted load is still dumped and its progress preserved.

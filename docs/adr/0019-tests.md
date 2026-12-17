# 0019 — Tests

What tests deliberately check, and why their fixtures look the way they do.

### Official standings fixture differs from re-scored totals

Where: `pipeline/tests/test_normalised_standings.py` — `season` fixture

The official standings in the normalised-standings fixture deliberately differ from any re-scored total. That way the endpoint cannot pass by echoing the official table.

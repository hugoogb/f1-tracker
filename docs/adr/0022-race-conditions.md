# 0022 — Race conditions

Weather and race control for races from 2023, derived in `pipeline/src/api/race_conditions.py` and served by `GET /api/seasons/{year}/races/{round}/conditions`.

### Periods are read off the message text

Where: `race_conditions.py` — `periods()`

OpenF1 has no period table, only messages, so the periods are derived. A safety car opens on `SAFETY CAR DEPLOYED` (not the `VIRTUAL` one) and closes on `SAFETY CAR IN THIS LAP` at that lap. A virtual safety car opens on `VIRTUAL SAFETY CAR DEPLOYED` and closes on `VIRTUAL SAFETY CAR ENDING` at that lap. A red flag opens on `flag == "RED"` and closes at the lap before the next `SESSION STARTED` (never below its own start); an early `SESSION STARTED` with no red flag open closes nothing. A red flag also closes any open safety car or virtual safety car at the lap before it, never below that period's start. A safety car deployed while a virtual one is open (no `VIRTUAL SAFETY CAR ENDING`) closes the virtual period at the lap before it, the same way. A rolling restart after a red flag (São Paulo 2024, lap 33: `SESSION STARTED` then `ROLLING START`) is not shaded as a safety car lap, because the feed sends no safety car message for it. Anything still open at the end closes at the race's last lap. Ranges are inclusive laps, matched on the uppercase text OpenF1 sends.

### Wet is what the tyres say

Where: `race_conditions.py` — `is_wet()`

A race is wet when any lap was run on `INTERMEDIATE` or `WET`, and unknown when there are no tyre rows. The rain sensor reports spray at the edge of a dry race and a drizzle nobody tyred for, so it is shown (rain laps) but never decides the label.

### Weather covers lap 1 to the chequered flag

Where: `race_conditions.py` — `weather_summary()`

Samples outside the race (no lap, or after the chequered flag when it is known) are left out of every range, so a rain shower on the way back to the garage does not make a dry race wet. Per-lap values are the mean of that lap's samples; a lap is rainy if any sample was.

### Only key messages are served

Where: `race_conditions.py` — `message_kind()`

The feed holds hundreds of messages (track limits, blue flags, DRS). The endpoint serves safety car, red flag, chequered, penalty (stewards' messages only, text starting `FIA STEWARDS:`), investigation, no-action and incident messages. Kinds are tested in that order, because `REVIEWED NO FURTHER INVESTIGATION` contains `INVESTIGATION` and must be a no-action, not an investigation. A stewards' `PENALTY SERVED` message is the sanction being completed, not a new one, so it has no kind; a `REPRIMAND` is a sanction and counts as a penalty. A race with no messages answers `available: false` rather than 404, so the page can say the data is not there.

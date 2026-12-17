# Attributions, Licences & Terms Compliance

F1 Tracker is an **unofficial** Formula 1 fan project. This document is the
authoritative record of every third-party source it uses and the obligation each
one imposes.

The list is deliberately short. Sources are only added when nothing already in
the project can supply the data, because every additional source is a standing
obligation someone has to keep honouring.

**Every obligation is attribution except one.** OpenF1, the source of lap
data from 2023, is CC BY-NC-SA 4.0. That keeps the project non-commercial and
puts the lap data taken from it under the same licence. See
[Commercial use](#commercial-use).

---

## Trademark disclaimer

> F1 Tracker is unofficial and is not associated in any way with the Formula 1
> companies. F1, FORMULA ONE, FORMULA 1, FIA FORMULA ONE WORLD CHAMPIONSHIP,
> GRAND PRIX and related marks are trade marks of Formula One Licensing B.V.
>
> Constructor and driver names are used for identification and editorial
> purposes only.

This notice is shown to end users in the site footer and on the `/attributions`
page, and must not be removed.

---

## Sources

### f1db — the dataset

| | |
|---|---|
| **Used for** | Seasons, races, circuits and their layouts, drivers, constructors, results, qualifying, sprint, pit stops, official standings — 1950 to present |
| **Also supplies** | The circuit layout SVGs in `apps/web/public/tracks/` |
| **Source** | <https://github.com/f1db/f1db> |
| **Licence** | [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) |
| **Obligations** | Credit f1db, link the licence, indicate changes |

**How we comply:** credited in the site footer, on `/attributions`, in the README
and in [LICENSE-DATA.md](LICENSE-DATA.md). Modifications are disclosed (we reshape
into a relational schema and derive additional statistics). The redistributed
dump in `docker/backups/` carries the same notice.

Ingestion downloads one versioned release artifact per run
(`src/ingestion/f1db.py`) rather than crawling an API, so there are no rate
limits to observe. Pin `F1DB_VERSION` for reproducible seeds.

> The circuit SVGs are credited by f1db to [Jules Roy](https://github.com/julesr0y),
> who published them separately as `f1-circuits-svg`. They ship with the dataset
> under the same CC BY 4.0 licence, so f1db's single credit covers both.

### Fast-F1 — session timing

| | |
|---|---|
| **Used for** | Lap-by-lap lap times, tyre stints and qualifying sector times, 2018 to late 2026 (2026 round 17) — the only data f1db does not carry. No longer fetched: since October 2026 it needs an F1 TV account, and Formula 1 refuses it from the server's IP. The rows it loaded are still served |
| **Source** | <https://github.com/theOehrly/Fast-F1> |
| **Licence** | MIT |

**How we comply:** credited by name in the footer, README and `/attributions`.
Session loads were throttled to 45 seconds apart (~500 calls/hr) while it was
used. The redistributed
dump in `docker/backups/` carries this data too — it is a full database dump —
and `docker/backups/README.md` credits both sources.

> Fast-F1 carries the same Formula One Licensing B.V. trademark disclaimer we
> reproduce above. Timing data originates from Formula 1's own systems and is
> used here for editorial and analytical purposes.

### OpenF1 — session timing, race control and weather from 2023

| | |
|---|---|
| **Used for** | Lap-by-lap lap times, tyre stints and qualifying sector times for every race since late 2026 (it covers 2023 onwards, and any 2023+ race still missing is filled from it), plus the race control messages and weather samples of every race from 2023 |
| **Source** | <https://openf1.org> (API `https://api.openf1.org/v1`) |
| **Licence** | [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Its FAQ describes it as for "non-commercial fan engagement" |
| **Obligations** | Credit OpenF1 and link the licence, indicate changes, no commercial use, share derived data under the same licence |

**How we comply:**

- Credited with its licence in the footer, on `/attributions`, in the README
  and in [LICENSE-DATA.md](LICENSE-DATA.md).
- Changes are disclosed: rows are reshaped into the per-lap tables Fast-F1
  filled, tyre stints are realigned to the pit out-laps, and position is read
  off its time series at each lap's end.
- Race control messages and weather are stored as served; the safety car, virtual safety car and red flag periods are derived from the message text, and the wet label from the tyres used.
- The lap data it supplies is redistributed only under CC BY-NC-SA 4.0. That
  covers the API and `docker/backups/latest.sql.gz`.
- The free tier's limit of 30 requests a minute is respected: the client in
  `pipeline/src/ingestion/openf1.py` paces itself at one request every 2.1 s
  and backs off on a 429.
- Only historical data is used, never the paid live feed.

> OpenF1 states that it is unofficial and not associated with the Formula 1
> companies. Its data originates from Formula 1's timing systems, like
> Fast-F1's.

### Natural Earth — world map geometry

| | |
|---|---|
| **Used for** | Country outlines behind the circuit world map (`apps/web/public/geo/world.geo.json`) |
| **Source** | <https://www.naturalearthdata.com/> |
| **Licence** | **Public domain** — no attribution required, no commercial restriction |

Properties are stripped to `name` and coordinates rounded to 2 decimal places to
reduce transfer size. Documented in `apps/web/public/geo/README.txt` as a
courtesy, not an obligation.

### Anthropic (Claude) — the Engineer chat sidebar

| | |
|---|---|
| **Used for** | Answers the Engineer chat sidebar. Each question is sent to the Claude API with the data the tools return; nothing a reader types is stored by this site |
| **Source** | <https://www.anthropic.com> |
| **Licence** | [Commercial API terms](https://www.anthropic.com/legal/commercial-terms) |

---

## Deliberately not used

Removed to shrink the compliance surface. Do not reintroduce any of these
without re-reading their terms and adding a row above.

| Source | Was used for | Why it was dropped |
|--------|--------------|--------------------|
| **jolpica-f1 (Ergast)** | The entire dataset | CC BY-NC-SA 4.0 — forbade commercial use and imposed share-alike on any derived dataset. Replaced by f1db (CC BY 4.0), which is also more complete |
| **OpenF1 headshots** | Current-era driver headshots | The images are Formula 1 press media. (OpenF1's timing data *is* used — see above.) |
| **TheSportsDB** | Current constructor logos | Shared free-tier key, linkback obligation, and team badges are registered trademarks |
| **Wikimedia Commons / Wikidata** | Historic driver photos, defunct team logos | Every file individually licensed, requiring per-image author and licence credit in perpetuity |
| **CARTO basemap tiles** | World map background | Mandatory visible CARTO **and** OpenStreetMap attribution; free tier non-commercial and capped at 75,000 mapviews/month |

Driver and constructor identity is rendered as initials on the team colour
(`components/ui/driver-avatar.tsx`, `components/ui/constructor-logo.tsx`). The
palette in `pipeline/src/ingestion/colors.py` is curated in-repo; colour values
are facts about liveries, not creative expression.

Most of f1db's 187 constructors are privateers nobody holds a livery record for,
and those are coloured from the FIA national racing colours instead — the shade
a country's cars were painted before commercial liveries were permitted in 1968,
varied per constructor so two entries in one grid stay apart. Both tiers are
ours and neither is sourced from a third party, so neither adds an obligation.

**On team logos specifically:** there is no free source. Wikimedia Commons
rejects fair-use uploads, so copyrighted team badges are simply not there;
English Wikipedia hosts them under article-specific non-free rationales that do
not transfer to other uses. Nominative fair use is a trademark doctrine with no
equivalent in copyright law, so it does not cure the copyright in the artwork.

---

## Commercial use

**Not permitted as the project stands.** f1db is CC BY 4.0, Fast-F1 is MIT
and Natural Earth is public domain, and all three permit it. OpenF1 does not:
it is CC BY-NC-SA 4.0, so the lap data it supplies (races from late 2026
onwards in practice) may only be used non-commercially and must be shared
under the same licence.

This was accepted on 2026-12-17. It was the only way to load lap data
automatically: since October 2026 Fast-F1 needs an F1 TV account, and Formula 1
refuses it from the server's datacentre IP even with one. The site is already
a free, non-commercial fan project. A commercial version would first have to:

- drop OpenF1's rows, or get OpenF1's permission through its contact page;
- get any other source of 2023+ timing past the datacentre block.

Formula One Licensing B.V. tolerates unofficial non-commercial fan use more
readily than commercial use, so a commercial version would want its own
trademark review. That is a trademark question, not a licensing one.

---

## Reporting a problem

If you are a rights holder and believe something here is used improperly, open an
issue at <https://github.com/hugoogb/f1-tracker/issues> and it will be removed
promptly.

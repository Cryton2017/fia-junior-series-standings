# Project Brief: FIA Junior Series Standings

## 1. Summary

The database behind **The Pitwall** app (repository `MotoTracker`). It's a folder of JSON files that the app reads straight from this repository's `main` branch through `raw.githubusercontent.com`, so GitHub is the server and the files are the API. It holds:

- **Formula 1, every season from 1950 to 2026:** calendars, driver standings, constructor standings (from 1958, when the championship began), race results, qualifying (from 1994 from Jolpica, and for every earlier round but the Indianapolis 500s from Wikipedia, decision 19), sprints (from 2021), sprint qualifying (from 2023, decision 10) and practice (from 1994, from formula1.com, with estimated session times to 2005, decision 26). 2026 was added from Jolpica once it finished (22 December 2026). The app reads the current F1 season from Jolpica first, and this repository is its fallback.
- **Formula 1, 2027 calendar:** 24 rounds with their dates, and the published sprint, qualifying and race times. Practice and sprint qualifying times are only known for Bahrain so far (decision 7).
- **Formula 2 and Formula 3, 2026:** calendars, standings and every session's results, made from CSVs with the converter.
- **Formula 2, 2017 to 2025, and Formula 3, 2019 to 2025:** the same, from each series' first season (GP2 and GP3 aren't included). 2025 F2 came from CSVs (decision 14); the rest from the official websites' own data, as the Internet Archive kept it, checked against Wikipedia and the FIA's final classifications (decisions 23 and 25), with every round's practice (decision 26).
- **Formula 2 and Formula 3, 2027 calendars:** rounds and dates from the FIA's announcement of 5 October 2026 (14 F2 rounds, 10 F3), without session times until the FIA publishes them (decision 6).
- **Circuit facts** (`db/circuits.json`) and each season's **laps and distances** (`db/<year>/season_rules.json`).
- **The CSVs** the junior data was made from (`imports/`), and circuit maps and skylines (`assets/`).

There is almost no code: one Python script, `generate_season_rules.py`.

**Where things are up to** (25 December 2026): F1 from 1950 to 2026, F2 from 2017 and F3 from 2019 to 2026 (decisions 23 and 25), and the 2027 calendars of all three series are in `db/`. Every CSV in `imports/` has been converted (2025 F2 in decision 14). The data work in The Pitwall's overhaul (its brief, phase 3) will change this repository: more junior seasons, and one driver ID across series (section 5).

## 2. How the three repositories fit together

```
 Jolpica (api.jolpi.ca) ──► fia-junior-series-data-converter/f1_app/fetch_f1_data.py ──┐
                                                                                        ▼
 F2/F3 websites ──► CSVs in imports/ ──► converter (app/converter.py) ──► JSON ──► db/ (this repo)
                                                                                        │
                                       The Pitwall app reads db/ live from main ◄───────┘
                                       (and the current F1 season from Jolpica)
```

- **fia-junior-series-data-converter** makes the JSON: `app/converter.py` turns F2 and F3 CSVs into Jolpica-shaped JSON, and `f1_app/fetch_f1_data.py` downloads a whole F1 season from Jolpica into `db/<year>/f1/`.
- **This repository** stores it. Converted files are copied into `db/` by hand and committed.
- **The Pitwall** reads it. Every installed copy of the app reads `main` live, so **a commit here is a release**: it reaches every user at once.

## 3. Layout

```
db/
  circuits.json                     circuit facts, keyed by circuit ID, with each layout and its years (decision 18)
  drivers.json                      { drivers: { <driver ID>: { givenName, familyName, otherIds } } }   (decision 16)
  drivers/<driver ID>.json          one driver's career: seasons, totals, and later facts and a photo (decision 27)
  version.json                      { version: "2026.12.28.1", updated: "2026-12-28" }: the data version (decision 29)
  <year>/
    season_rules.json               laps and distances: circuit ID → series → rules
    <series>/                       f1, f2 or f3
      calendar.json                 { races: [{ round, slug, name, track, sessions }] }
      driverStandings.json          { standings: [...] }
      constructorStandings.json     { standings: [...] }   (F1 from 1958)
      <round>/
        feature.json  qualifying.json  sprint.json          { results: [...] }
        sprint2.json                                           (junior rounds with two sprints, 2021, decision 25)
        fp1.json … fp4.json  practice.json                 (practice: F1 from 1994, F2 and F3 from their first seasons, decision 26)
        feature1.json feature2.json qualifying1.json qualifying2.json   (double-header rounds)
        sprintqualifying.json                                  (F1 sprint rounds from 2023, decisions 10 and 11)
imports/<year>/<series>/[<round>/]<session>.csv   source CSVs for the converter
assets/
  circuits/<circuit ID>.webp        the circuit's latest layout (white line on transparent)
  circuits/layouts/<map>.webp       each layout's map, named in circuits.json   (decision 18)
  skylines/<circuit ID>.webp        the city the race is tied to (the app's Calendar)
  photos/<circuit ID>.webp          the circuit itself (the app's Race details)   (decision 18)
  credits.json                      who made each photo and traced map, and its licence   (decision 18)
generate_season_rules.py
```

### Shapes
Everything follows Jolpica's (Ergast's) shape, so the app reads every series the same way.
- **Calendar:** `round` (string), `slug` (Jolpica's `circuitId`), `name`, `track`, and `sessions`: session key → ISO time in UTC (`fp1`, `fp2`, `fp3`, `practice`, `qualifying`, `sprintqualifying`, `sprint`, `feature`, and for a round with two of a session, `qualifying1`/`qualifying2`, `feature1`/`feature2` and so on, with no space (decision 9); `python check_data.py` rejects any other name). Old seasons with no session times used `T00:00:00Z`; F1 from 1950 to 2005 now has estimated race and qualifying times instead (decision 20). A future round whose timetable isn't published has `"sessions": {}` and `"dates": { "start", "end" }` (local dates, `YYYY-MM-DD`), and gets its session times once they're out (decision 6).
- **Standings:** `position`, `points`, `wins`, `Driver` (`driverId`, `givenName`, `familyName`), and `Constructors` (a list) for drivers or `Constructor` for teams. F1 files are Jolpica's own records, with extra fields.
- **Results:** `position`, `Driver` (`driverId`, `givenName`, `familyName`), `Constructor` (`constructorId`, `name`), `Time` (`time`, and `group` / `groupPosition` for split junior qualifying, `"NA"` when not split), `status`. A cancelled session is `{ "results": [], "sessionStatus": "Cancelled" }`.
- **Circuits:** `country`, `timezone` (IANA, used for the app's Track Time), `length`, `corners`, `firstGP`, `lapRecords` per series: the circuit as it is now, or as last raced. 31 entries (Paul Ricard twice, decision 17).
  - **`layouts`** (decision 18, added gradually): the track as it was in each period, so a season shows the track it raced on. Each is `{ "from": 1950, "to": 1951, "length": "4.649 km", "corners": 8, "lapRecords": { "f1": "…" }, "map": "silverstone-1950" }`; `to` is left out while the layout is in use. A layout used only for certain rounds names them instead of years: `"rounds": ["f1/2020/16"]` (Bahrain's outer loop). The circuit's own `length`, `corners` and `lapRecords` stay those of its latest layout, for app versions that don't read layouts.
- **Credits** (`assets/credits.json`, decision 18): `{ "mapData": "…", "images": { "skylines/monza.webp": { "subject": "Milan", "author": "…", "licence": "CC BY-SA 4.0", "licenceUrl": "…", "source": "<Commons page>", "changes": "cropped and resized" } } }`. `mapData` credits OpenStreetMap for the maps drawn from it.
- **Season rules:** `featureLaps`, `featureDistance`, `hasSprint`, `sprintLaps` per circuit and series, made by `generate_season_rules.py` from the results and `circuits.json` (distances from the layout raced that round, decision 18).

### IDs
- **Circuits:** Jolpica's `circuitId` everywhere: calendars, `circuits.json`, season rules and image names. The app's bundled images use the same IDs.
- **Teams:** F1 uses Jolpica's `constructorId`. F2 and F3 use the converter's IDs (`campos`, `art_grand_prix`, `invicta`, …), which must match The Pitwall's `TEAM_COLORS`.
- **Drivers:** F1 uses Jolpica's `driverId` (`norris`, `max_verstappen`). Junior standings use `given-family` slugs (`rafael-camara`); junior results have the same slugs as that season's standings (decision 15). Each driver has **one driver ID for their whole career** (decision 16): Jolpica's for anyone who has raced in F1, the converter's slug otherwise, never changed once given. `drivers.json` lists every driver the data knows by more than one ID, with the others in `otherIds`; any ID not in it is its driver's only one. Files already published keep the IDs they were written with.

## 4. Rules for changing the data
- **Keep released app versions working.** Don't rename or move files or folders, and don't remove or rename fields. Add new files and fields alongside the old ones.
- Keep Jolpica's shape. A change to it is a change in all three repositories, and needs the user's agreement first.
- New circuits need an entry in `circuits.json` (with the IANA time zone and its layouts), a map for each layout, and a credited skyline and photo where one can be had. The app reads them from here; it bundles only its defaults (The Pitwall's decision 30).
- **Every photo and traced map needs a credit** in `assets/credits.json`: a free licence (CC0, CC BY or CC BY-SA, public domain), its author and the page it came from (decision 18). `check_data.py` rejects a photo or skyline without one; only the two default pictures need none. The skylines from before credits were kept have all been replaced (`LEGACY_SKYLINES` is empty).
- Check JSON is valid before committing; one broken file breaks that screen for every user.
- **Move the data version on** with `python bump_version.py` in every commit that changes `db/` or `assets/` (decision 29); `check_data.py` checks it.

## 5. Known issues
1. ~~**Driver IDs differ between series**~~ (decision 16): `drivers.json` gives each driver one ID.
2. ~~**2025 F2 isn't converted**~~ (decision 14). ~~There are no F2 seasons before 2025, and no F3 seasons before 2026~~: F2 goes back to 2017 and F3 to 2019 (decisions 23 and 25).
3. **`season_rules.json` is keyed by circuit**, so a season that visits a circuit twice (2020 Bahrain and Silverstone, Austria in 2020 and 2021) can hold only one set of laps for it.
4. ~~**`circuits.json` covers 40 circuits** (39, plus Paul Ricard under both `paul_ricard` and `ricard`, decision 17), so most historic F1 circuits have no facts, and their race distances are 0.000 km.~~ *Fixed* (25 December 2026): every circuit F1 has raced on has facts (79 entries), with each layout, the years it was used, its length, corners, F1 lap record and map, and every round's race distance comes from the layout raced that year. The 2026-era circuits' maps are redrawn from OpenStreetMap, with credited photos and skylines, and their older layouts are in too (Monza's banking, the old 14 km Spa, the earlier Silverstones, Monacos and Interlagos). A few old layouts with no drawing to trace share the nearest one's map (Monaco 1950 and 1973 to 1996, Monza 1972 to 1975, Catalunya 1994).
5. **The images in `assets/` aren't used by the app yet**; it bundles its own copies.
6. **Whitespace differs:** converted junior files use a compact hand style, F1 files are `indent=2`. Harmless, but noisy in diffs.

## 6. Decisions
The numbered decision log is in `DECISIONS.md`.

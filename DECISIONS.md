# Decisions

The numbered log of decisions about this data. `PROJECT_BRIEF.md` says what's here; this file records the choices behind it and why.

- Numbers are permanent. Never renumber or delete a decision. If one is replaced, add a new decision and mark the old one *(replaced by decision N)*.
- Add new decisions at the end, in the same commit as the change they describe.

Decisions 1 to 5 were recorded on 22 December 2026, when this file was created. They describe choices made before then, as the files and git history show them.

1. **GitHub is the server.** The Pitwall reads these files from `main` through `raw.githubusercontent.com`, so there's no backend to run or pay for. The cost is that every commit reaches every user at once.
2. **Jolpica's shape for every series**, so the app reads F2 and F3 exactly as it reads F1.
3. **Circuits use Jolpica's `circuitId`** in calendars, `circuits.json`, season rules and image names (unified October 2026).
4. **Historic F1 is stored here, not fetched live.** Every season from 1950 to 2025 was downloaded from Jolpica with the converter repository's `fetch_f1_data.py` (October 2026), so the app needs Jolpica only for the current season.
5. **Season rules are generated**, by `generate_season_rules.py`, from each season's results and `circuits.json`, with fallback distances when laps aren't known.
6. **Future calendars carry dates, not guessed times** (22 December 2026). The 2027 F2 and F3 calendars were added from the FIA's announcement of 5 October 2026, which gives each round's dates but no session times. Each round has `"dates": { "start", "end" }` and empty `sessions`, filled in when the FIA publishes the timetables. Why: a placeholder time such as midnight UTC would show wrong times in The Pitwall, and the wrong day in the Americas. Installed versions of the app show such rounds as "Date TBC"; the redesign will show the dates. `dates` is a new field, so nothing that reads the old shape breaks.
7. **The 2027 F1 calendar is added before Jolpica has it** (the user's decision, 22 December 2026). `db/2027/f1/calendar.json` has every round's `dates` and the times F1 published on 9 December 2026: sprint, qualifying and race for all 24 rounds, and practice 1 and sprint qualifying for Bahrain only (from PlanetF1's schedule, to be checked against the FIA timetable). The sources give the sprint and qualifying times but not their days, so both are written on the day before the race, as on every sprint weekend RacingNews365 lists. Local times were turned into UTC with each circuit's time zone, and the race times were checked against RacingNews365's UK times; they agree except Australia, where the clocks go back on race morning and RacingNews365's UK time misses it. Sessions without a published time are left out, so The Pitwall counts down to midnight on the weekend's first day (its decision 23). When Jolpica publishes 2027, the app reads Jolpica first; this file is then only the fallback.
8. **Finished F1 seasons are copied from Jolpica** (22 December 2026). 2026 was downloaded with the converter repository's `fetch_f1_data.py` once the season ended, as the earlier seasons were (decision 4). Jolpica's data is copied as it is, including qualifying lists with fewer rows than starters (rounds 1 and 14).

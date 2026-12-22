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

# AGENTS.md

These are the shared instructions for every coding agent working on this repo. Tool-specific files (such as CLAUDE.md) only point here. Put all rules in this file, so every agent follows the same ones.

This repository is the JSON database behind The Pitwall app (repository `MotoTracker`), read live from `main`. The full description is in `PROJECT_BRIEF.md`. Read it before changing anything. The numbered decision log is in `DECISIONS.md`; search it before changing an area.

## Commands
- `python generate_season_rules.py`: rebuild every `db/<year>/season_rules.json` from the results and `db/circuits.json`
- `python bump_version.py`: move the data version (`db/version.json`) on; run it in every commit that changes `db/` or `assets/`
- `python check_data.py`: check every file in `db/` before committing: the JSON parses, session and results-file names are known, session times are UTC or a date, `dates` are real days, from 2023 every circuit is in `circuits.json`, and `drivers.json` gives no ID to two drivers and names only IDs the data uses. It changes nothing

## Dev machine and testing
- The dev machine is an M6 Mac Mini with 16GB RAM and only 256GB of internal storage, so keep disk use low.
- When testing is finished, delete old simulator runtimes and stale Xcode DerivedData. Always keep the iOS runtime we currently test on, and ask before deleting any runtime.
- Test on local iOS simulators and Android emulators using local builds. Do not use EAS cloud builds, Expo cloud simulators or Maestro Cloud unless I ask.
- Reuse existing simulators. One simulator can hold all of my apps, so only create another when a different screen size is needed, such as for App Store screenshots.
- Shut simulators and emulators down when finished with them.
- Use Maestro, run locally, for UI tests and screenshots. Write each test script to work on both iOS and Android where possible.

## Rules
- **A commit to `main` is a release.** Every installed copy of The Pitwall reads `main` live. Never rename, move or delete files or folders in `db/`, and never remove or rename fields, unless the user agrees and the app has been changed to match. Add alongside instead.
- Keep Jolpica's (Ergast's) JSON shape (brief, section 3). A change to the shape is a change in all three repositories (this one, `MotoTracker` and `fia-junior-series-data-converter`), and needs the user's agreement first.
- Circuits are identified by Jolpica's `circuitId`, everywhere.
- Run `python check_data.py` before every commit, and fix what it reports.
- **Every data change moves the data version on** (decision 29): run `python bump_version.py` in the same commit. `check_data.py` stops a commit that changes `db/` or `assets/` without it.
- Don't edit files in `imports/` by hand; they're the source CSVs as downloaded.

## Workflow
- For anything beyond a small data correction, propose a plan first and wait for approval.
- When a decision is made, add it to the end of `DECISIONS.md` in the same commit, and update the brief if it's affected.
- Only commit or push when the user asks.

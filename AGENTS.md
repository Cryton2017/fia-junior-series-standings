# AGENTS.md

These are the shared instructions for every coding agent working on this repo. Tool-specific files (such as CLAUDE.md) only point here. Put all rules in this file, so every agent follows the same ones.

This repository is the JSON database behind The Pitwall app (repository `MotoTracker`), read live from `main`. The full description is in `PROJECT_BRIEF.md`. Read it before changing anything. The numbered decision log is in `DECISIONS.md`; search it before changing an area.

## Commands
- `python generate_season_rules.py`: rebuild every `db/<year>/season_rules.json` from the results and `db/circuits.json`
- To check every JSON file parses: `python -c "import json,glob;[json.load(open(f,encoding='utf-8')) for f in glob.glob('db/**/*.json',recursive=True)]"`

## Rules
- **A commit to `main` is a release.** Every installed copy of The Pitwall reads `main` live. Never rename, move or delete files or folders in `db/`, and never remove or rename fields, unless the user agrees and the app has been changed to match. Add alongside instead.
- Keep Jolpica's (Ergast's) JSON shape (brief, section 3). A change to the shape is a change in all three repositories (this one, `MotoTracker` and `fia-junior-series-data-converter`), and needs the user's agreement first.
- Circuits are identified by Jolpica's `circuitId`, everywhere.
- Check every JSON file parses before committing.
- Don't edit files in `imports/` by hand; they're the source CSVs as downloaded.

## Workflow
- For anything beyond a small data correction, propose a plan first and wait for approval.
- When a decision is made, add it to the end of `DECISIONS.md` in the same commit, and update the brief if it's affected.
- Only commit or push when the user asks.

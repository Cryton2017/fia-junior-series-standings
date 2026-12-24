"""Checks the database before a commit: run `python check_data.py`.

A commit to `main` reaches every installed copy of The Pitwall at once
(decision 1), and calendars are written by hand, so a typo goes straight to
users. This script reads every file in `db/` and stops with a list of
problems if any of these is wrong. It never changes a file.

- Every JSON file parses.
- Every calendar session has a known name (decision 9), so The Pitwall can
  label it and find its results: `fp1` to `fp3`, `practice`, and
  `qualifying`, `sprintqualifying`, `sprint` and `feature`, each optionally
  numbered 1 or 2 for a round with two of them. No spaces.
- Every session time is UTC (`2027-03-12T11:30:00Z`) or a date alone
  (`2027-03-12`), and is a real date.
- A round's `dates`, when present, are real days with start no later than end.
- From 2023 on, every round's circuit is in `circuits.json`, because the app
  takes the track's time zone from there (older circuits aren't there yet).
- Every results file has a known name, with the same rules as sessions.
"""

import glob
import json
import os
import re
import sys
from datetime import date, datetime

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db")

# A session name: practice sessions, or a competitive session with an
# optional 1 or 2 for double-header rounds (decision 9).
SESSION_NAME = re.compile(r"^(fp[1-3]|practice|(qualifying|sprintqualifying|sprint|feature)[12]?)$")
UTC_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# The first season whose circuits must all be in circuits.json.
CIRCUITS_FROM = 2023


def is_real_day(text):
    """True when text is YYYY-MM-DD and names a day that exists."""
    if not DAY.match(text):
        return False
    try:
        date.fromisoformat(text)
        return True
    except ValueError:
        return False


def is_session_time(text):
    """True when text is a UTC time or a date alone, and is a real moment."""
    if is_real_day(text):
        return True
    if not UTC_TIME.match(text):
        return False
    try:
        datetime.strptime(text, "%Y-%m-%dT%H:%M:%SZ")
        return True
    except ValueError:
        return False


def load_all(problems):
    """Parses every JSON file in db/, returning {path: data} for those that parse."""
    loaded = {}
    for path in sorted(glob.glob(os.path.join(DB, "**", "*.json"), recursive=True)):
        try:
            with open(path, encoding="utf-8") as f:
                loaded[path] = json.load(f)
        except (OSError, ValueError) as error:
            problems.append(f"{rel(path)}: doesn't parse ({error})")
    return loaded


def rel(path):
    """The path from db/, with forward slashes, for messages."""
    return os.path.relpath(path, DB).replace(os.sep, "/")


def check_calendar(path, calendar, circuits, problems):
    """Checks one db/<year>/<series>/calendar.json."""
    year = int(rel(path).split("/")[0])
    for race in calendar.get("races", []):
        where = f"{rel(path)} round {race.get('round', '?')}"
        for name, when in (race.get("sessions") or {}).items():
            if not SESSION_NAME.match(name):
                problems.append(f"{where}: unknown session name {name!r}")
            if not isinstance(when, str) or not is_session_time(when):
                problems.append(f"{where}: {name} time {when!r} isn't UTC or a date")
        dates = race.get("dates")
        if dates is not None:
            start, end = dates.get("start", ""), dates.get("end", "")
            if not (is_real_day(start) and is_real_day(end)):
                problems.append(f"{where}: dates {dates!r} aren't real days")
            elif start > end:
                problems.append(f"{where}: dates start after they end")
        if year >= CIRCUITS_FROM and race.get("slug") not in circuits:
            problems.append(f"{where}: circuit {race.get('slug')!r} isn't in circuits.json")


def driver_ids_in_data(loaded):
    """Every driverId in the standings and results files."""
    found = set()
    for path, data in loaded.items():
        parts = rel(path).split("/")
        if len(parts) < 3 or not isinstance(data, dict):
            continue
        rows = data.get("standings") or data.get("results") or []
        if not isinstance(rows, list):
            continue
        for row in rows:
            driver = row.get("Driver") if isinstance(row, dict) else None
            if isinstance(driver, dict) and driver.get("driverId"):
                found.add(driver["driverId"])
    return found


def check_drivers(drivers, in_data, problems):
    """
    Checks db/drivers.json (decision 16): each driver's one ID, with a name
    and the other IDs the data uses for them. No ID may belong to two drivers,
    and each must appear in the data, which catches a mistyped ID.
    """
    owner = {}
    for driver_id, driver in (drivers.get("drivers") or {}).items():
        where = f"drivers.json {driver_id!r}"
        if not isinstance(driver, dict):
            problems.append(f"{where}: isn't an object")
            continue
        if not driver.get("givenName") or not driver.get("familyName"):
            problems.append(f"{where}: needs givenName and familyName")
        others = driver.get("otherIds", [])
        if not isinstance(others, list) or not all(isinstance(o, str) and o for o in others):
            problems.append(f"{where}: otherIds must be a list of IDs")
            continue
        for one in [driver_id, *others]:
            if one in owner:
                problems.append(f"{where}: {one!r} also belongs to {owner[one]!r}")
            owner[one] = driver_id
            if one not in in_data:
                problems.append(f"{where}: {one!r} isn't in any standings or results file")


def main():
    """Runs every check and exits with 1 if anything is wrong."""
    problems = []
    loaded = load_all(problems)
    circuits = loaded.get(os.path.join(DB, "circuits.json"), {})
    drivers = loaded.get(os.path.join(DB, "drivers.json"))
    if drivers is not None:
        check_drivers(drivers, driver_ids_in_data(loaded), problems)

    for path, data in loaded.items():
        parts = rel(path).split("/")
        # db/<year>/<series>/calendar.json
        if len(parts) == 3 and parts[2] == "calendar.json":
            check_calendar(path, data, circuits, problems)
        # db/<year>/<series>/<round>/<session>.json
        if len(parts) == 4 and not SESSION_NAME.match(parts[3][: -len(".json")]):
            problems.append(f"{rel(path)}: unknown results file name")

    if problems:
        print(f"{len(problems)} problem(s):")
        for problem in problems:
            print(f"  {problem}")
        sys.exit(1)
    print(f"All {len(loaded)} files are fine.")


if __name__ == "__main__":
    main()

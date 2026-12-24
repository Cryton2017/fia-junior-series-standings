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
- Each circuit's `layouts` (decision 18), when present: each layout has
  years (`from`, and `to` unless still in use) or named `rounds`, a length,
  corners (when known) and a map in `assets/circuits/layouts/`; year ranges don't
  overlap; and the circuit's own length is its latest layout's, which is
  what app versions without layouts show.
- `assets/credits.json` (decision 18): every credit names a picture that
  exists, with a subject, author, licence and source, and every circuit
  photo and skyline has a credit.
"""

import glob
import json
import os
import re
import sys
from datetime import date, datetime

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db")
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

# A session name: practice sessions, or a competitive session with an
# optional 1 or 2 for double-header rounds (decision 9).
SESSION_NAME = re.compile(r"^(fp[1-3]|practice|(qualifying|sprintqualifying|sprint|feature)[12]?)$")
UTC_TIME = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
DAY = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# The first season whose circuits must all be in circuits.json.
CIRCUITS_FROM = 2023
# A round a layout is kept for: series/season/round, such as f1/2020/16.
LAYOUT_ROUND = re.compile(r"^(f1|f2|f3)/\d{4}/\d+$")
# A map's name: lower case, digits, _ and -.
MAP_NAME = re.compile(r"^[a-z0-9_-]+$")
# Pictures that need no credit: the repo's old defaults.
UNCREDITED = {"circuits/default.webp", "skylines/default.webp"}
# The skylines from before credits were kept (decision 18), allowed until each
# is replaced by a credited one; take a circuit off as its new skyline goes in.
LEGACY_SKYLINES = {
    "albert_park", "americas", "bahrain", "baku", "catalunya", "hungaroring",
    "imola", "interlagos", "jeddah", "losail", "madring", "marina_bay",
    "miami", "monaco", "monza", "red_bull_ring", "rodriguez", "sepang",
    "shanghai", "silverstone", "spa", "suzuka", "vegas", "villeneuve",
    "yas_marina", "zandvoort",
}
UNCREDITED |= {f"skylines/{circuit}.webp" for circuit in LEGACY_SKYLINES}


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


def check_layouts(circuit_id, circuit, problems):
    """
    Checks one circuit's `layouts` (decision 18): the track as it was in
    each period, so a season shows the track it raced on. A layout used only
    for some rounds (Bahrain's outer loop in 2020) names them in `rounds`
    instead of years.
    """
    layouts = circuit.get("layouts")
    if layouts is None:
        return
    where = f"circuits.json {circuit_id!r}"
    if not isinstance(layouts, list) or not layouts:
        problems.append(f"{where}: layouts must be a non-empty list")
        return
    spans = []
    for index, layout in enumerate(layouts):
        at = f"{where} layout {index + 1}"
        if not isinstance(layout, dict):
            problems.append(f"{at}: isn't an object")
            continue
        if not isinstance(layout.get("length"), str) or not re.match(r"^\d+\.\d{3} km$", layout["length"]):
            problems.append(f"{at}: length must be like '5.891 km'")
        # Left out when no source gives a count (Pescara), so the app shows a dash.
        if "corners" in layout and not isinstance(layout["corners"], int):
            problems.append(f"{at}: corners, when given, must be a number")
        name = layout.get("map")
        if not isinstance(name, str) or not MAP_NAME.match(name):
            problems.append(f"{at}: map must be a file name such as {circuit_id}-1950")
        elif not os.path.exists(os.path.join(ASSETS, "circuits", "layouts", f"{name}.webp")):
            problems.append(f"{at}: assets/circuits/layouts/{name}.webp is missing")
        records = layout.get("lapRecords", {})
        if not isinstance(records, dict) or not all(k in ("f1", "f2", "f3") for k in records):
            problems.append(f"{at}: lapRecords must be keyed f1, f2 or f3")
        rounds = layout.get("rounds")
        if rounds is not None:
            if not isinstance(rounds, list) or not all(isinstance(r, str) and LAYOUT_ROUND.match(r) for r in rounds):
                problems.append(f"{at}: rounds must be like 'f1/2020/16'")
            continue
        start, end = layout.get("from"), layout.get("to")
        if not isinstance(start, int) or (end is not None and (not isinstance(end, int) or end < start)):
            problems.append(f"{at}: needs a from year, and a to year no earlier, or rounds")
            continue
        spans.append((start, end if end is not None else 9999, index + 1))
    spans.sort()
    for (_, end, first), (start, _, second) in zip(spans, spans[1:]):
        if start <= end:
            problems.append(f"{where}: layouts {first} and {second} overlap")
    if spans:
        latest = layouts[spans[-1][2] - 1]
        if circuit.get("length") != latest.get("length"):
            problems.append(f"{where}: length must be the latest layout's, {latest.get('length')!r}")


def check_credits(problems):
    """
    Checks assets/credits.json (decision 18): who made each photo and drawing
    the repo didn't, under which licence, and where it came from. Every
    circuit photo and skyline needs one; maps drawn from OpenStreetMap are
    covered by its one credit, and a map traced from a drawing needs its own.
    """
    path = os.path.join(ASSETS, "credits.json")
    if not os.path.exists(path):
        return
    try:
        with open(path, encoding="utf-8") as f:
            credits = json.load(f)
    except (OSError, ValueError) as error:
        problems.append(f"assets/credits.json: doesn't parse ({error})")
        return
    images = credits.get("images", {})
    for name, credit in images.items():
        where = f"assets/credits.json {name!r}"
        if not os.path.exists(os.path.join(ASSETS, name)):
            problems.append(f"{where}: no such picture")
        if not isinstance(credit, dict) or not all(
            isinstance(credit.get(k), str) and credit[k] for k in ("subject", "author", "licence", "source")
        ):
            problems.append(f"{where}: needs subject, author, licence and source")
    for folder in ("photos", "skylines"):
        for picture in glob.glob(os.path.join(ASSETS, folder, "*.webp")):
            name = f"{folder}/{os.path.basename(picture)}"
            if name not in images and name not in UNCREDITED:
                problems.append(f"assets/{name}: has no credit in assets/credits.json")

def main():
    """Runs every check and exits with 1 if anything is wrong."""
    problems = []
    loaded = load_all(problems)
    circuits = loaded.get(os.path.join(DB, "circuits.json"), {})
    drivers = loaded.get(os.path.join(DB, "drivers.json"))
    if drivers is not None:
        check_drivers(drivers, driver_ids_in_data(loaded), problems)
    if isinstance(circuits, dict):
        for circuit_id, circuit in circuits.items():
            if isinstance(circuit, dict):
                check_layouts(circuit_id, circuit, problems)
    check_credits(problems)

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

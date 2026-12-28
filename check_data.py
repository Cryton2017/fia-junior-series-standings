"""Checks the database before a commit: run `python check_data.py`.

A commit to `main` reaches every installed copy of The Pitwall at once
(decision 1), and calendars are written by hand, so a typo goes straight to
users. This script reads every file in `db/` and stops with a list of
problems if any of these is wrong. It never changes a file.

- Every JSON file parses.
- Every calendar session has a known name (decision 9), so The Pitwall can
  label it and find its results: `fp1` to `fp4` (four in 2004 and 2005), `practice`, and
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
- Each driver's career, `db/drivers/<id>.json` (decision 27): named after its
  `driverId`, with at least one season. Its `about`, when present, has only
  the known facts, each named by a source with a link. A driver under 18 (decision 22 in the
  app) has no date of birth, town or bio, and anyone with a date of birth is
  18 or over today. Its `photo` is a picture in `assets/drivers/` with a
  credit, and no one under 18 has one.
- `db/version.json` (decision 29) is `{ "version": "YYYY.MM.DD.N", "updated":
  "YYYY-MM-DD" }`, and whenever anything in `db/` or `assets/` has changed
  since the last commit, the version has moved on too (run
  `python bump_version.py`), so the app's Settings and data emails name the
  data people saw.
"""

import glob
import json
import os
import re
import subprocess
import sys
from datetime import date, datetime

DB = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db")
ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")

# A session name: practice sessions, or a competitive session with an
# optional 1 or 2 for double-header rounds (decision 9).
SESSION_NAME = re.compile(r"^(fp[1-4]|practice|(qualifying|sprintqualifying|sprint|feature)[12]?)$")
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
LEGACY_SKYLINES: set = set()  # every one has been replaced (24 December 2026)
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


def credit_images():
    """The pictures assets/credits.json credits, or none when it can't be read."""
    try:
        with open(os.path.join(ASSETS, "credits.json"), encoding="utf-8") as f:
            return json.load(f).get("images", {})
    except (OSError, ValueError, AttributeError):
        return {}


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
    for folder in ("photos", "skylines", "drivers"):
        for picture in glob.glob(os.path.join(ASSETS, folder, "*.webp")):
            name = f"{folder}/{os.path.basename(picture)}"
            if name not in images and name not in UNCREDITED:
                problems.append(f"assets/{name}: has no credit in assets/credits.json")

# The facts a driver's `about` may hold; anything else (where they live, for
# one) is a mistake. under18 drivers may hold only UNDER_18_FACTS.
# otherNationalities lists a driver's other nationalities after the main one (decision 28).
ABOUT_FACTS = {"dateOfBirth", "birthYear", "dateOfDeath", "under18", "nationality", "otherNationalities", "birthplace",
               "birthCountry", "bio", "sources"}
UNDER_18_FACTS = {"under18", "nationality", "otherNationalities", "birthCountry", "sources"}


def age_on(born, today):
    """Whole years from a YYYY-MM-DD birthday to today."""
    year, month, day = (int(x) for x in born.split("-"))
    return today.year - year - ((today.month, today.day) < (month, day))


def check_career(path, career, images, problems, today=None):
    """Checks one db/drivers/<id>.json (decision 27)."""
    today = today or date.today()
    where = rel(path)
    name = os.path.basename(path)[: -len(".json")]
    if not isinstance(career, dict) or career.get("driverId") != name:
        problems.append(f"{where}: driverId isn't {name!r}")
        return
    if not career.get("seasons"):
        problems.append(f"{where}: has no seasons")
    about = career.get("about")
    if about is not None:
        unknown = set(about) - ABOUT_FACTS
        if unknown:
            problems.append(f"{where}: about has unknown facts {sorted(unknown)}")
        sources = about.get("sources")
        if not isinstance(sources, list) or not sources:
            problems.append(f"{where}: about has no sources")
        else:
            # Every fact needs a source that names it and links to it.
            sourced = {fact for source in sources if isinstance(source, dict) and source.get("url")
                       for fact in source.get("facts", [])}
            unsourced = set(about) - {"sources", "under18"} - sourced
            if unsourced:
                problems.append(f"{where}: no source for {sorted(unsourced)}")
        others = about.get("otherNationalities")
        if others is not None and (not isinstance(others, list) or not others
                                   or not all(isinstance(o, str) and o.strip() for o in others)
                                   or about.get("nationality") in others or len(set(others)) != len(others)):
            problems.append(f"{where}: otherNationalities must be a list of other nationalities, each once, without the main one")
        if about.get("under18"):
            extra = set(about) - UNDER_18_FACTS
            if extra:
                problems.append(f"{where}: under 18, so mustn't have {sorted(extra)}")
        born = about.get("dateOfBirth")
        if born is not None:
            if not is_real_day(born):
                problems.append(f"{where}: dateOfBirth {born!r} isn't a day")
            elif age_on(born, today) < 18:
                problems.append(f"{where}: under 18, so mustn't have a date of birth")
    photo = career.get("photo")
    if photo is not None:
        file = photo.get("file", "") if isinstance(photo, dict) else ""
        if not file.startswith("drivers/") or not os.path.exists(os.path.join(ASSETS, file)):
            problems.append(f"{where}: photo {file!r} isn't in assets/drivers/")
        elif file not in images:
            problems.append(f"{where}: photo {file!r} has no credit in assets/credits.json")
        if about is None or about.get("under18") or about.get("dateOfBirth") is None:
            problems.append(f"{where}: a photo needs a known adult (a date of birth 18 or more years ago)")


VERSION = re.compile(r"^(\d{4})\.(\d{2})\.(\d{2})\.([1-9]\d*)$")


def version_key(version):
    """A version as numbers to compare: 2026.12.28.2 -> (2026, 12, 28, 2)."""
    return tuple(int(x) for x in VERSION.match(version).groups())


def check_version(info, problems):
    """db/version.json's shape: a version of the day and count, and that day as `updated`."""
    if not isinstance(info, dict) or not isinstance(info.get("version"), str) or not VERSION.match(info["version"]):
        problems.append("db/version.json: needs a version such as 2026.12.28.1 (run python bump_version.py)")
        return False
    y, m, d, _ = version_key(info["version"])
    if info.get("updated") != f"{y:04d}-{m:02d}-{d:02d}" or not is_real_day(info["updated"]):
        problems.append("db/version.json: updated must be the version's day, as YYYY-MM-DD")
        return False
    return True


def check_version_moved_on(info, problems):
    """Anything changed in db/ or assets/ since the last commit means a newer version than the last commit's.
    Skipped outside a git checkout."""
    root = os.path.dirname(os.path.abspath(__file__))
    try:
        status = subprocess.run(["git", "status", "--porcelain", "--", "db", "assets"], cwd=root,
                                capture_output=True, text=True, check=True).stdout
        before = subprocess.run(["git", "show", "HEAD:db/version.json"], cwd=root, capture_output=True, text=True)
    except (OSError, subprocess.CalledProcessError):
        return
    changed = [line[3:].strip().strip('"') for line in status.splitlines() if line.strip()]
    if not [p for p in changed if p != "db/version.json"]:
        return
    try:
        last = json.loads(before.stdout).get("version") if before.returncode == 0 else None
    except ValueError:
        last = None
    if last and VERSION.match(last) and version_key(info["version"]) <= version_key(last):
        problems.append(f"db/version.json: the data has changed but the version is still {info['version']} "
                        "(run python bump_version.py)")


def main():
    """Runs every check and exits with 1 if anything is wrong."""
    problems = []
    loaded = load_all(problems)
    images = credit_images()
    circuits = loaded.get(os.path.join(DB, "circuits.json"), {})
    drivers = loaded.get(os.path.join(DB, "drivers.json"))
    if drivers is not None:
        check_drivers(drivers, driver_ids_in_data(loaded), problems)
    if isinstance(circuits, dict):
        for circuit_id, circuit in circuits.items():
            if isinstance(circuit, dict):
                check_layouts(circuit_id, circuit, problems)
    check_credits(problems)
    version = loaded.get(os.path.join(DB, "version.json"))
    if version is None:
        problems.append("db/version.json: missing (run python bump_version.py)")
    elif check_version(version, problems):
        check_version_moved_on(version, problems)

    for path, data in loaded.items():
        parts = rel(path).split("/")
        # db/<year>/<series>/calendar.json
        if len(parts) == 3 and parts[2] == "calendar.json":
            check_calendar(path, data, circuits, problems)
        # db/drivers/<id>.json
        if len(parts) == 2 and parts[0] == "drivers":
            check_career(path, data, images, problems)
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

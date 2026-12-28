"""Moves the data version on: run `python bump_version.py` in the same commit as any change to `db/`
or `assets/` (decision 29). The Pitwall shows the version in Settings and puts it in its data emails,
so a report says which data the person was looking at.

`db/version.json` is `{ "version": "2026.12.28.1", "updated": "2026-12-28" }`: the day of the last
data change, then a count of the changes made that day. A change on a new day starts again at 1.
`check_data.py` stops a commit that changes the data without moving the version on.
"""

import json
import os
from datetime import date

PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "db", "version.json")


def next_version(current, today):
    """The version after `current` (or None) on `today`: the next count on the same day, else 1."""
    day = today.strftime("%Y.%m.%d")
    if current and current.rsplit(".", 1)[0] == day:
        return f"{day}.{int(current.rsplit('.', 1)[1]) + 1}"
    return f"{day}.1"


def main():
    """Writes the next version to db/version.json and prints it."""
    current = None
    if os.path.exists(PATH):
        with open(PATH, encoding="utf-8") as f:
            current = json.load(f).get("version")
    today = date.today()
    version = next_version(current, today)
    with open(PATH, "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"version": version, "updated": today.isoformat()}, indent=2) + "\n")
    print(f"Data version {current or '(none)'} -> {version}")


if __name__ == "__main__":
    main()

"""Import local history only. Leave all source files intact."""

import argparse
from contextlib import closing
import sqlite3
import json
from pathlib import Path

from src.collectors import COLLECTORS
from src.database import backup, open_store, profile_lock
from src.settings import PROFILES, load_settings


def legacy_rows(directory):
    rows = {}
    for entry in COLLECTORS:
        file = directory / entry.key / entry.history
        if not file.is_file():
            continue
        data = json.loads(file.read_text(encoding="utf-8-sig"))
        if isinstance(data, list):
            data = dict.fromkeys(map(str, data), {})
        if not isinstance(data, dict):
            raise ValueError(f"Invalid history in {file}")
        for key, item in data.items():
            stamp = item.get("visited") if isinstance(item, dict) else item
            if stamp is not None and not isinstance(stamp, str):
                raise ValueError(f"Invalid timestamp in {file}")
            rows[entry.key, str(key)] = stamp
    for file in (directory / "microsoft").glob("microsoft_*ids.txt"):
        for line in file.read_text(encoding="utf-8-sig").splitlines():
            if line.strip():
                rows.setdefault(("microsoft", line.strip()), None)
    if not rows:
        raise ValueError(f"No historical IDs found in {directory}")
    return rows


def migrate(settings, directory):
    rows = legacy_rows(directory)
    with open_store(settings) as db:
        if db.execute("SELECT 1 FROM seen LIMIT 1").fetchone():
            backup(db, settings)
        with db:
            before = db.total_changes
            db.executemany("INSERT OR IGNORE INTO seen VALUES (?, ?, ?)",
                           [(key, job, date) for (key, job), date in rows.items()])
            added = db.total_changes - before
            actual = {(key, job): date for key, job, date in db.execute("SELECT * FROM seen")}
            if not rows.keys() <= actual.keys():
                raise RuntimeError("Incomplete history import")
            if len(actual) == added and actual != rows:
                raise RuntimeError("Imported timestamps differ from the source")
        if added:
            backup(db, settings)
    return added, len(rows)


def restore(settings, source):
    """Check a snapshot and restore it only to an empty destination."""
    target = settings.database
    with profile_lock(target):
        if target.exists() or any(target.parent.glob(f"{target.name}-*")):
            raise FileExistsError(f"Move the existing database and sidecar files to safety first: {target}")
        temp = target.with_suffix(".restore")
        if temp.exists():
            raise FileExistsError(temp)
        try:
            with closing(sqlite3.connect(source.resolve().as_uri() + "?mode=ro", uri=True)) as snapshot:
                if snapshot.execute("PRAGMA integrity_check").fetchall() != [("ok",)]:
                    raise ValueError("Damaged backup")
                if snapshot.execute("SELECT name FROM profile").fetchall() != [(settings.profile,)]:
                    raise ValueError("Wrong profile for this backup")
                snapshot.execute("SELECT employer, job_id, first_seen FROM seen LIMIT 0")
                snapshot.execute("SELECT employer, seconds FROM timings LIMIT 0")
                with closing(sqlite3.connect(temp)) as copy:
                    snapshot.backup(copy)
            temp.replace(target)
        finally:
            temp.unlink(missing_ok=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, required=True)
    command = parser.add_mutually_exclusive_group(required=True)
    command.add_argument("--source", type=Path, help="Directory containing legacy company folders")
    command.add_argument("--restore", type=Path, help="Restore a snapshot into an empty destination")
    args = parser.parse_args()
    settings = load_settings(args.profile)
    if args.restore:
        restore(settings, args.restore)
        print(f"Restored {settings.database}")
        return
    added, total = migrate(settings, args.source)
    print(f"{settings.profile}: verified {total} IDs, added {added}")


if __name__ == "__main__":
    main()

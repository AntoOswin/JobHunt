"""One SQLite writer per profile. Collector processes have no database access."""

from contextlib import closing, contextmanager
from datetime import datetime, timezone
import os
import sqlite3


@contextmanager
def profile_lock(database):
    database.parent.mkdir(parents=True, exist_ok=True)
    with database.with_suffix(".lock").open("a+b") as handle:
        handle.seek(0)
        try:
            if os.name == "nt":
                import msvcrt
                msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(handle, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError as error:
            raise RuntimeError(f"Cannot lock {database.stem}. Check for another active run.") from error
        yield  # Closing the handle releases the OS lock, including after a crash.


@contextmanager
def open_store(settings):
    path = settings.database
    with profile_lock(path), closing(sqlite3.connect(path)) as db:
        db.executescript("""
            CREATE TABLE IF NOT EXISTS profile (name TEXT PRIMARY KEY);
            CREATE TABLE IF NOT EXISTS seen (
                employer TEXT NOT NULL, job_id TEXT NOT NULL, first_seen TEXT,
                PRIMARY KEY (employer, job_id)
            ) WITHOUT ROWID;
            CREATE TABLE IF NOT EXISTS timings (
                employer TEXT PRIMARY KEY, seconds REAL NOT NULL
            );
        """)
        with db:
            db.execute("INSERT OR IGNORE INTO profile VALUES (?)", (settings.profile,))
            if db.execute("SELECT name FROM profile").fetchall() != [(settings.profile,)]:
                raise ValueError("History belongs to another profile")
        yield db


def backup(db, settings):
    directory = settings.database.parent / "backups" / settings.profile
    directory.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    target = directory / f"history-{stamp}.db"
    temp = target.with_suffix(".tmp")
    try:
        with closing(sqlite3.connect(temp)) as copy:
            db.backup(copy)
            if copy.execute("PRAGMA quick_check").fetchone() != ("ok",):
                raise RuntimeError("Snapshot failed integrity check")
        temp.replace(target)
    finally:
        temp.unlink(missing_ok=True)
    pattern = "history-" + "[0-9]" * 8 + "T" + "[0-9]" * 12 + "Z.db"
    for old in sorted(directory.glob(pattern), reverse=True)[settings.backup_count:]:
        old.unlink()
    return target


def record_matches(db, key, jobs, all_current=False):
    """Stage new IDs inside the caller's publication transaction."""
    history = dict(db.execute("SELECT job_id, first_seen FROM seen WHERE employer=?", (key,)))
    now = datetime.now(timezone.utc).isoformat()
    displayed = []
    additions = []
    for job in jobs:
        job_id = str(job.id)
        old = next((k for k in (job_id, *job.previous_ids) if k in history), None)
        if all_current or old is None:
            displayed.append(job)
        if job_id not in history:
            history[job_id] = history[old] if old is not None else now
            additions.append((key, job_id, history[job_id]))
    db.executemany("INSERT INTO seen VALUES (?, ?, ?)", additions)
    return displayed


def schedule(db, entries):
    # Start expensive boards immediately even on the first run.
    region, = db.execute("SELECT name FROM profile").fetchone()
    costs = {"deloitte": 60, "disney": 18, "servicenow": 12, "oracle": 16}
    if region == "california":
        costs.update(apple=62, nvidia=48)
    costs.update(db.execute("SELECT employer, seconds FROM timings"))
    return sorted(entries, key=lambda entry: -costs.get(entry.key, 0))


def record_time(db, key, elapsed):
    db.execute("""
        INSERT INTO timings VALUES (?, ?)
        ON CONFLICT(employer) DO UPDATE SET seconds = 0.7 * seconds + 0.3 * excluded.seconds
    """, (key, elapsed))

"""Run a regional job search and publish the report before committing seen IDs."""

import argparse
import sqlite3
from time import monotonic

from src.database import backup, open_store, record_matches, record_time, schedule
from src.report import open_report_in_chrome, publish, render
from src.runner import run_collectors
from src.settings import PROFILES, load_settings


def generate(settings, *, all_current=False, verbose=False):
    with open_store(settings) as db:
        backup(db, settings)
        ordered = schedule(db, settings.entries)
        total = len(ordered)
        print(f"[INFO] {settings.profile.title()} | {total} employers | "
              f"{min(settings.max_workers, total)} workers | {settings.timeout_seconds}s per attempt")
        started = monotonic()
        results = run_collectors(settings, ordered, verbose)
        with db:
            for key, result in results.items():
                if not result.failure:
                    result.jobs = record_matches(db, key, result.jobs, all_current)
                    record_time(db, key, result.elapsed)
            publish(settings.report, render(settings, results, all_current))

    passed = sum(not result.failure for result in results.values())
    print(f"SUMMARY: {passed}/{total} collectors completed successfully in {monotonic() - started:.1f}s.")
    if passed < total:
        print(f"WARNING: {total - passed} collector(s) could not be checked. See the report for details.")
    print(f"[INFO] Results written to {settings.report}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, default="washington")
    parser.add_argument("--only", help="run just these comma-separated keys, including disabled boards")
    parser.add_argument("--exclude", help="skip these comma-separated keys for one run")
    parser.add_argument("--all-current", action="store_true", help="include previously seen postings")
    parser.add_argument("--no-browser", action="store_true", help="save without launching Chrome")
    parser.add_argument("--verbose", action="store_true", help="show each collector's output and duration")
    args = parser.parse_args()
    try:
        settings = load_settings(args.profile, args.only, args.exclude)
        generate(settings, all_current=args.all_current, verbose=args.verbose)
    except (ValueError, OSError, RuntimeError, sqlite3.Error) as error:
        parser.exit(1, f"Report failed: {error}\n")
    if settings.open_browser and not args.no_browser:
        open_report_in_chrome(settings.report, settings.chrome_profile)


if __name__ == "__main__":
    main()

import json
import os
import sqlite3
import subprocess
import sys
import unittest
from contextlib import closing, redirect_stdout
from dataclasses import replace
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import generate_html
from src.collectors import BY_KEY, ROOT
from src.database import backup, open_store, record_matches, record_time, schedule
from src.job_postings import Job
from src.migrate import migrate, restore
from src.runner import Result
from src.settings import load_settings


JOB = Job("current", "Engineer", "https://example.org/job", ("Seattle, WA",), previous_ids=("old",))


class HistoryTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.settings = replace(load_settings(only="apple,oracle"), root=self.root, backup_count=2)
        self.ca = replace(load_settings("california", only="apple"), root=self.root)

    def test_legacy_import_is_repeatable_and_preserves_alias_dates(self):
        for key, records in [("apple", {"old": {"visited": "original"}}), ("oracle", [1, "2"])]:
            source = self.root / key / BY_KEY[key].history
            source.parent.mkdir()
            source.write_text(json.dumps(records))
        self.assertEqual(migrate(self.settings, self.root), (3, 3))
        self.assertEqual(migrate(self.settings, self.root), (0, 3))
        with open_store(self.settings) as db, db:
            self.assertEqual(record_matches(db, "apple", [JOB]), [])
            self.assertEqual(record_matches(db, "apple", [JOB], True), [JOB])
            self.assertEqual(record_matches(db, "oracle", [JOB]), [JOB])
            self.assertEqual(db.execute("SELECT first_seen FROM seen WHERE employer='apple' AND job_id='current'").fetchone(), ("original",))

    def test_independent_history_and_exclusive_lock(self):
        with open_store(self.settings) as first, open_store(self.ca) as second, first, second:
            with self.assertRaisesRegex(RuntimeError, "lock"):
                with open_store(self.settings):
                    self.fail("Second writer entered")
            for db in (first, second):
                self.assertEqual(record_matches(db, "apple", [JOB]), [JOB])
        with open_store(self.settings) as db:
            self.assertEqual(record_matches(db, "apple", [JOB]), [])

    def test_backup_is_consistent_and_retention_is_bounded(self):
        with open_store(self.settings) as db:
            with db:
                record_matches(db, "apple", [JOB])
            for _ in range(4):
                snapshot = backup(db, self.settings)
            self.assertEqual(len(list(snapshot.parent.glob("*.db"))), 2)
            with closing(sqlite3.connect(snapshot)) as restored:
                self.assertEqual(restored.execute("PRAGMA integrity_check").fetchone(), ("ok",))
                self.assertEqual(restored.execute("SELECT * FROM seen").fetchall(), db.execute("SELECT * FROM seen").fetchall())

    def test_restore_refuses_wrong_profile_and_existing_database(self):
        with open_store(self.settings) as db:
            with db:
                record_matches(db, "apple", [JOB])
            snapshot = backup(db, self.settings)
        with self.assertRaises(ValueError):
            restore(self.ca, snapshot)
        with self.assertRaises(FileExistsError):
            restore(self.settings, snapshot)
        fresh = replace(self.settings, root=self.root / "restored")
        restore(fresh, snapshot)
        with open_store(fresh) as db:
            self.assertEqual(db.execute("SELECT job_id FROM seen").fetchall(), [("current",)])

    def test_report_replacement_failure_rolls_back_new_ids(self):
        self.settings.report.parent.mkdir()
        self.settings.report.write_text("prior")
        original = Path.replace

        def fail_report(path, target):
            if target == self.settings.report:
                raise PermissionError("busy")
            return original(path, target)

        with patch("generate_html.run_collectors", return_value={"apple": Result([JOB]), "oracle": Result([])}), \
             patch.object(Path, "replace", fail_report), redirect_stdout(StringIO()):
            with self.assertRaises(PermissionError):
                generate_html.generate(self.settings)
        self.assertEqual(self.settings.report.read_text(), "prior")
        with open_store(self.settings) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM seen").fetchone(), (0,))
            self.assertEqual(db.execute("SELECT COUNT(*) FROM timings").fetchone(), (0,))

    def test_only_published_results_advance_history(self):
        def fake(*args):
            return {"apple": Result([JOB]), "oracle": Result([], "timeout")}
        with patch("generate_html.run_collectors", side_effect=fake), redirect_stdout(StringIO()):
            for all_current, visible in [(False, True), (False, False), (True, True)]:
                generate_html.generate(self.settings, all_current=all_current)
                report = self.settings.report.read_text(encoding="utf-8")
                self.assertEqual(JOB.url in report, visible)
                self.assertIn("Errored out (1/2)", report)
        with open_store(self.settings) as db:
            self.assertEqual(db.execute("SELECT employer FROM timings").fetchall(), [("apple",)])

    def test_schedule_learns_without_changing_display_order(self):
        entries = (BY_KEY["oracle"], BY_KEY["deloitte"], BY_KEY["apple"])
        with open_store(self.settings) as db, db:
            self.assertEqual(schedule(db, entries)[0].key, "deloitte")
            record_time(db, "apple", 90)
            self.assertEqual(schedule(db, entries)[0].key, "apple")
            self.assertEqual(entries[0].key, "oracle")

    def test_profile_aliases_and_temporary_switches(self):
        self.assertEqual(load_settings("anto").profile, "california")
        self.assertEqual(load_settings("vikram").profile, "washington")
        entries = load_settings(only="microsoft,oracle", exclude="oracle").entries
        self.assertEqual(entries, (BY_KEY["microsoft"],))
        for only in ("", "unknown"):
            with self.assertRaises(ValueError):
                load_settings(only=only)
        with self.assertRaises(ValueError):
            load_settings(only="apple", exclude="apple")

    def test_local_override_and_bad_configuration(self):
        directory = self.root / "config"
        directory.mkdir()
        (directory / "washington.json").write_bytes((ROOT / "config/washington.json").read_bytes())
        local = directory / "washington.local.json"
        local.write_text('{"companies":{"microsoft":true},"max_workers":4}')
        settings = load_settings(root=self.root)
        self.assertIn(BY_KEY["microsoft"], settings.entries)
        self.assertEqual(settings.max_workers, 4)
        for invalid in ('{"max_workers":0}', '{"companies":{"typo":true}}',
                        '{"companies":{"apple":1}}', '{"max_workers":2,"max_workers":5}'):
            local.write_text(invalid)
            with self.assertRaises(ValueError):
                load_settings(root=self.root)

    def test_state_selection_in_isolated_workers(self):
        checks = """
from src.job_postings import matches_locations
from src.job_locations import eligible_locations
from src.region import CALIFORNIA
assert matches_locations("Palo Alto, CA") == CALIFORNIA
assert matches_locations("Ontario, CA, United States") == CALIFORNIA
assert not matches_locations("Remote - CA", "San Jose, Costa Rica")
assert bool(eligible_locations(("Remote - US",),"Applicants must live in WA.")) != CALIFORNIA
assert matches_locations("Seattle, WA") != CALIFORNIA
assert matches_locations("Palo Alto, CA", "Seattle, WA")
assert not matches_locations("Washington, DC", "Toronto, CA", "Remote", "Bangalore, India")
assert matches_locations("US Remote")
assert bool(eligible_locations(("Remote - US",),"Excluding California.")) != CALIFORNIA
assert bool(eligible_locations(("Remote - US",),"Must reside in Washington.")) != CALIFORNIA
from src.adapters.facebook import SEARCH_OFFICES
assert ("Bellevue, WA" in SEARCH_OFFICES) != CALIFORNIA
"""
        for state in ("california", "washington"):
            subprocess.run([sys.executable, "-c", checks], check=True, cwd=ROOT,
                           env={**os.environ, "JOBHUNT_STATE": state})

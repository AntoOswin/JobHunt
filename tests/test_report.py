import os
import subprocess
import unittest
from contextlib import redirect_stdout
from dataclasses import replace
from io import StringIO
from unittest.mock import patch

from bs4 import BeautifulSoup

from src.career_response import BOARD_UNAVAILABLE_EXIT_CODE
from src.collectors import BY_KEY, company
from src.job_postings import Job
from src.progress import Progress, progress_line
from src.report import make_status_table, render
from src.runner import Result, run_board, run_collectors
from src.settings import load_settings


class ReportTests(unittest.TestCase):
    def test_status_tables_follow_jobs_and_count_enabled_collectors(self):
        entries = (company("jobs", "Has jobs"), company("empty", "No matches"),
                   company("failed", "Request failed"))
        settings = replace(load_settings(), entries=entries)
        results = {"jobs": Result([Job("1", "Software Engineer", "https://example.com/job")]),
                   "empty": Result([]), "failed": Result([], "unavailable")}
        page = BeautifulSoup(render(settings, results, False), "html.parser")
        self.assertEqual([item.get_text() for item in page.select("h2, .report-status th")],
                         ["Has jobs", "Errored out (1/3)", "No new jobs found (1/3)"])
        self.assertIn("1 job across 1 employer", page.header.get_text())
        self.assertIn("2/3 checked successfully", page.header.get_text())
        self.assertEqual([link["href"] for link in page.select("nav a")], ["#errored", "#no-jobs"])
        self.assertEqual(page.select_one(".report-status.errored td").get_text(),
                         "Request failed (site unavailable)")

    def test_maintenance_skips_retries_and_keeps_the_provider_message(self):
        response = subprocess.CompletedProcess([], BOARD_UNAVAILABLE_EXIT_CODE, "", "Under maintenance")
        with patch("src.runner.subprocess.run", return_value=response) as worker:
            result = run_board(BY_KEY["oracle"], load_settings(), print)
        self.assertEqual(result, Result([], "unavailable", "Under maintenance"))
        worker.assert_called_once()

    def test_malformed_worker_output_retries_then_fails(self):
        response = subprocess.CompletedProcess([], 0, "bad json", "")
        with patch("src.runner.subprocess.run", return_value=response) as worker, patch("src.runner.sleep"):
            result = run_board(BY_KEY["apple"], replace(load_settings(), max_attempts=2), lambda _: None)
        self.assertEqual(worker.call_count, 2)
        self.assertEqual(result.failure, "error")

    def test_timeout_is_not_an_empty_board(self):
        with patch("src.runner.subprocess.run", side_effect=subprocess.TimeoutExpired("test", 1)) as worker:
            result = run_board(BY_KEY["apple"], load_settings(), print)
        self.assertEqual(result.failure, "timeout")
        worker.assert_called_once()

    def test_all_current_report_omits_empty_navigation_and_escapes_links(self):
        settings = load_settings("california", only="apple")
        results = {"apple": Result([Job("1", "Engineer <II>", "https://example.org/?id=1&v=2")])}
        page = BeautifulSoup(render(settings, results, True), "html.parser")
        self.assertIn("All current matches", page.header.get_text())
        self.assertIn("California", page.header.get_text())
        self.assertNotIn("Oracle", page.header.get_text())
        self.assertIsNone(page.nav)
        self.assertIsNone(page.select_one(".report-status"))
        self.assertEqual(page.td.get_text(), "Engineer <II>")
        self.assertEqual(page.a["href"], "https://example.org/?id=1&v=2")

    def test_active_workers_exclude_queued_and_completed_names(self):
        output = StringIO()
        with patch.object(output, "isatty", return_value=True), redirect_stdout(output), patch(
            "src.progress.shutil.get_terminal_size", return_value=os.terminal_size((120, 24)),
        ):
            progress = Progress(3)
            progress.start("Oracle")
            progress.start("Stripe")
            self.assertIn("Running: Stripe, Oracle", output.getvalue().splitlines()[-1])
            progress.finish("Stripe", True, "")
            self.assertTrue(output.getvalue().rstrip().endswith("Running: Oracle"))
            progress.start("Deloitte")
            progress.finish("Oracle", True, "")
            progress.refresh()
            self.assertIn("Waiting for Deloitte (", output.getvalue().splitlines()[-1])
            progress.finish("Deloitte", True, "")
            self.assertTrue(output.getvalue().rstrip().endswith("3/3 (100%)"))

    def test_bar_fits_terminal_and_counts_extra_workers(self):
        names = ["Walmart Global Tech", "Google", "Oracle", "F5"]
        self.assertIn("Walmart Global Tech, Google, Oracle +1", progress_line(10, 72, names, 120))
        for columns in (12, 36, 64, 80, 130):
            line = progress_line(10, 72, names, columns)
            self.assertLess(len(line), columns)
            self.assertIn("10/72", line)
            if columns >= 36:
                self.assertIn(names[0], line)

    def test_empty_status_table_is_omitted(self):
        self.assertEqual(
            make_status_table("Errored out", [], "errored", 3), ""
        )

    def test_console_redraws_the_bar_only_when_interactive(self):
        entries = (company("ok", "Worked"), company("failed", "Failed"))
        settings = replace(load_settings(), entries=entries, max_workers=1)

        def run(entry, options, log):
            if entry.key == "failed":
                log("[RETRY] Failed")
                return Result([], "error", "Request failed")
            return Result([])

        for interactive in (True, False):
            output = StringIO()
            with patch.object(output, "isatty", return_value=interactive), redirect_stdout(output), patch(
                "src.runner.run_board", side_effect=run,
            ), patch("src.progress.shutil.get_terminal_size", return_value=os.terminal_size((100, 24))):
                run_collectors(settings, entries)
            progress = output.getvalue()
            self.assertIn("[RETRY] Failed\n", progress)
            self.assertIn("[ERROR] Failed - Request failed", progress)
            if interactive:
                self.assertRegex(progress, r"\r\[PROGRESS\] \|[^|]+\| 1/2 \(50%\)")
                self.assertRegex(progress, r"2/2 \(100%\) *\n")
                self.assertIn("Waiting for Failed", progress)
            else:
                self.assertIn("[PROGRESS] 1/2 [SUCCESS] Completed Worked", progress)
                self.assertNotIn("\r", progress)

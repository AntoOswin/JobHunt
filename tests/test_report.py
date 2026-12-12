import os
import subprocess
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bs4 import BeautifulSoup

import generate_html
from src.career_response import BOARD_UNAVAILABLE_EXIT_CODE
from src.collectors import company


class ReportTests(unittest.TestCase):
    def test_status_tables_follow_jobs_and_count_enabled_collectors(self):
        entries = (
            company("jobs", "Has jobs", "jobs", "jobs"),
            company("empty", "No matches", "jobs", "jobs"),
            company("failed", "Request failed", "jobs", "jobs"),
        )
        with TemporaryDirectory() as directory:
            report = Path(directory) / "report.html"
            with patch.multiple(generate_html, SCRIPTS=entries, HTML_OUTPUT=report), patch(
                "generate_html.read_output_file",
                side_effect=["Software Engineer : https://example.com/job", "No new jobs found."],
            ):
                generate_html.write_report(
                    {"Has jobs", "No matches"}, unavailable_collectors={"Request failed"}, archive_previous=False,
                )

            page = BeautifulSoup(report.read_text(encoding="utf-8"), "html.parser")
            self.assertEqual(
                [item.get_text() for item in page.select("h2, .report-status th")],
                ["Has jobs", "Errored out (1/3)", "No new jobs found (1/3)"],
            )
            self.assertEqual(page.select_one(".report-status.errored td").get_text(),
                             "Request failed (site unavailable)")

    def test_maintenance_skips_retries_and_keeps_the_provider_message(self):
        entry = company("closed", "Career site", "jobs", "jobs")
        error = subprocess.CalledProcessError(BOARD_UNAVAILABLE_EXIT_CODE, ["collector"], stderr="Under maintenance")
        with patch("generate_html.run_script", side_effect=error) as runner, patch("generate_html.sleep") as delay:
            self.assertEqual(
                generate_html.run_script_with_name(entry),
                (entry, False, "", "Under maintenance", "unavailable"),
            )
        runner.assert_called_once()
        delay.assert_not_called()

    def test_empty_status_table_is_omitted(self):
        self.assertEqual(
            generate_html.make_status_table("Errored out", [], "errored", 3), ""
        )

    def test_console_redraws_the_bar_only_when_interactive(self):
        entries = (
            company("ok", "Worked", "jobs", "jobs"),
            company("failed", "Failed", "jobs", "jobs"),
        )

        def run(entry, all_current, *, log_retry):
            if entry.key == "failed":
                log_retry("[RETRY] Failed")
                return entry, False, "", "Request failed", "error"
            return entry, True, "", "", None

        for interactive in (True, False):
            with self.subTest(interactive=interactive):
                output = StringIO()
                with patch.object(output, "isatty", return_value=interactive), redirect_stdout(output), patch.multiple(
                    generate_html, SCRIPTS=entries, MAX_CONCURRENT_COLLECTORS=1,
                ), patch("sys.argv", ["generate_html.py"]), patch(
                    "generate_html.run_script_with_name", side_effect=run,
                ), patch("generate_html.write_report"), patch("generate_html.open_report_in_chrome"), patch(
                    "generate_html.shutil.get_terminal_size", return_value=os.terminal_size((100, 24)),
                ):
                    generate_html.main()

                progress = output.getvalue().split("DETAILED OUTPUT FROM EACH SCRIPT:")[0]
                self.assertIn("[RETRY] Failed\n", progress)
                self.assertIn("[ERROR] Failed - Script failed", progress)
                if interactive:
                    self.assertRegex(progress, r"\r\[PROGRESS\] \|[^|]+\| 1/2 \(50%\)")
                    self.assertRegex(progress, r"2/2 \(100%\) *\n")
                    self.assertRegex(progress, r"Waiting for (Worked|Failed)")
                else:
                    self.assertRegex(progress, r"\[PROGRESS\] [12]/2 \[SUCCESS\] Completed Worked")
                    self.assertNotIn("\r", progress)

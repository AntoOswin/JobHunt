import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from bs4 import BeautifulSoup

import generate_html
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
                generate_html.write_report({"Has jobs", "No matches"}, archive_previous=False)

            page = BeautifulSoup(report.read_text(encoding="utf-8"), "html.parser")
            self.assertEqual(
                [item.get_text() for item in page.select("h2, .report-status th")],
                ["Has jobs", "Errored out (1/3)", "No new jobs found (1/3)"],
            )

    def test_empty_status_table_is_omitted(self):
        self.assertEqual(
            generate_html.make_status_table("Errored out", [], "errored", 3), ""
        )

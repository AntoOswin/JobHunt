import unittest
from unittest.mock import MagicMock, patch

import requests

from src.adapters import airbnb, amd, stripe
from src.career_response import CareerBoardUnavailable
from src.collectors import BY_KEY
from src.engineering_jobs import greenhouse_jobs
from src.job_postings import is_relevant_role


class EmployerTests(unittest.TestCase):
    def test_airbnb_requires_local_office_or_explicit_remote_evidence(self):
        scope = airbnb.posting_scope
        self.assertIsNone(scope("San Francisco, United States", "Live and Work Anywhere"))
        self.assertIsNone(scope("San Francisco, CA", "Your Location: This position is hybrid."))
        self.assertIsNone(scope("United States", "Your Location: This role is not US - Remote Eligible."))
        self.assertIsNone(scope("San Francisco, CA", "US - Remote Eligible. You must live in California."))
        self.assertIsNone(scope("United States", "US - Remote Eligible. Excluding Washington."))
        self.assertIn("Washington", scope("Seattle, WA", "Must be based either in Seattle or San Francisco."))
        self.assertIn("San Francisco", scope("San Francisco, CA", "Your Location: This position is US - Remote Eligible."))
        self.assertIn("U.S. remote", scope("United States", "Eligible for remote work within the United States."))

    def test_amd_connect_timeout_stops_the_board(self):
        with patch.object(amd.requests, "get", side_effect=requests.ConnectTimeout) as get:
            with self.assertRaises(CareerBoardUnavailable):
                list(amd.collect_jobs())
            get.assert_called_once()

    def test_stripe_live_facets_and_pagination_merge_locations(self):
        def hit(place):
            return {"identifier": "42:" + place, "greenhouseId": 42, "title": "Software Engineer",
                    "slug": "software-engineer", "location": {"name": place}}

        def respond(n, place):
            return MagicMock(json=lambda: {"page": n, "total": 2, "hits": [hit(place)]})

        us = "North America--United States--"
        seattle, remote = us + "Seattle", us + "Remote in United States"
        locations = [{"value": us + city, "label": city}
                     for city in ("Seattle", "Remote in United States", "New York")]
        data = {"facets": {"locations": locations}, "initialData": {"hits": []}}
        with patch.object(stripe, "fetch_jobs", return_value=data), patch.object(stripe, "request_session") as factory:
            session = factory.return_value.__enter__.return_value
            session.get.side_effect = [respond(1, seattle), respond(2, remote)]
            job, = stripe.collect_jobs()
            self.assertEqual(job.locations, ("Seattle", "Remote in United States"))
            self.assertEqual(job.url, "https://stripe.com/careers/listing/software-engineer/42")
            self.assertEqual(session.get.call_args.kwargs["params"], {"locations": [seattle, remote], "page": 2})
            session.get.side_effect = [respond(1, remote), respond(2, remote)]
            with self.assertRaisesRegex(ValueError, "Repeated"):
                list(stripe.collect_jobs())

    def test_stripe_empty_results_require_zero_total(self):
        locations = [{"value": "North America--United States--Seattle", "label": "Seattle"}]
        with patch.object(stripe, "request_session") as factory:
            response = factory.return_value.__enter__.return_value.get.return_value
            response.json.return_value = {"page": 1, "total": 0, "hits": []}
            self.assertEqual(list(stripe.search_jobs(locations)), [])
            response.json.return_value["total"] = 1
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                list(stripe.search_jobs(locations))

    def test_nintendo_uses_the_named_job_page(self):
        with patch("src.engineering_jobs.request_session") as factory:
            session = factory.return_value.__enter__.return_value
            session.get.return_value.json.return_value = {"jobs": [
                {"id": 42, "title": "Engineer", "location": {"name": "Redmond, WA"},
                 "absolute_url": "https://careers.nintendo.com/?gh_jid=42"}]}
            job, = greenhouse_jobs("nintendo")
            self.assertEqual(job.url, "https://careers.nintendo.com/jobs/42/")

    def test_non_software_roles_on_new_boards(self):
        self.assertFalse(is_relevant_role("Director, Enterprise SaaS Sales - Capital One Software (Remote)"))
        self.assertFalse(is_relevant_role("Structural Packaging Engineer"))
        self.assertTrue(is_relevant_role("Software Engineer - Data Center Tooling"))

    def test_aerospace_employers_use_software_families(self):
        for key in ("boeing", "blueorigin"):
            entry = BY_KEY[key]
            with patch("src.engineering_jobs.workday_jobs", return_value=[]) as search:
                list(entry.adapter()(*entry.args))
                self.assertEqual(search.call_args.kwargs["required_facet"][0], "jobFamilyGroup")
                self.assertIn("Software", search.call_args.kwargs["required_facet"][1])

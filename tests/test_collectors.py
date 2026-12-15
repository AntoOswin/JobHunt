import json
import unittest
from unittest.mock import MagicMock, patch

import requests

from src.adapters import stripe
from src.region import LABEL
from src.adapters.apple import collect_jobs as apple_jobs
from src.adapters.atlassian import role_location
from src.engineering_jobs import ashby_jobs, greenhouse_jobs, request_session, workday_jobs, workday_session
from src.adapters.google import collect_jobs as google_jobs
from src.adapters.hpe import accepts_posting
from src.adapters.hubspot import collect_jobs as hubspot_jobs
from src.job_locations import eligible_locations, workday_location_ids
from src.job_postings import Job, is_relevant_role, matches_locations
from src.collectors import BY_KEY, COLLECTORS, fetch
from src.adapters.servicenow import parse_office_jobs, parse_posting
from src.adapters.snap import parse_results as parse_snap_results


class CollectorTests(unittest.TestCase):
    def test_every_registration_resolves_and_has_a_unique_key(self):
        self.assertEqual(len(BY_KEY), len(COLLECTORS))
        self.assertEqual(len({c.name for c in COLLECTORS}), len(COLLECTORS))
        for entry in COLLECTORS:
            with self.subTest(company=entry.key):
                self.assertTrue(callable(entry.adapter()))

    def test_worker_deduplicates_without_side_effects(self):
        job = Job("current", "Software Engineer", "https://example.org/job", ("Seattle, WA",))
        with patch("src.adapters.uber.collect_jobs", return_value=[job, job]):
            self.assertEqual(fetch(BY_KEY["uber"]), [job])

    def test_relevant_titles_can_use_adjacent_roles_or_unusual_seniority(self):
        for title in (
            "Member of Technical Staff, Compute",
            "Principal Site Reliability Engineer",
            "Cloud & Customer Solutions Engineer - DC GPU",
        ):
            with self.subTest(title=title):
                self.assertTrue(is_relevant_role(title))
        self.assertFalse(is_relevant_role("Software Engineer, Intern"))

    def test_location_scope(self):
        self.assertTrue(matches_locations("Palo Alto, CA; Seattle, WA"))
        self.assertTrue(matches_locations("Remote - United States (Pacific Time)"))
        self.assertTrue(matches_locations("Remote, AMER"))
        for location in ("Remote", "Remote - California", "Remote - India", "Remote, APAC", "Washington, DC", "Portland, OR"):
            with self.subTest(location=location):
                self.assertFalse(matches_locations(location))

    def test_remote_exclusions_keep_seattle_offices_and_distinguish_washington_dc(self):
        locations = ("Remote - US", "Seattle Office", "New York, NY")
        self.assertEqual(
            eligible_locations(locations, "This role is not eligible to be hired in CA or Washington."),
            ("Seattle Office", "New York, NY"),
        )
        self.assertEqual(
            eligible_locations(locations, "Remote, except Washington D.C."), locations,
        )
        self.assertEqual(eligible_locations(("Remote - US (excluding WA)",), ""), ())

    def test_remote_residency_rules_keep_washington_and_optional_preferences(self):
        remote = "Remote - United States"
        for description, expected in (
            ("Must be based in California or Massachusetts.", False),
            ("This role is only open to candidates based in Colorado and Arizona.", False),
            ("Must reside in the Eastern or Pacific time zone.", True),
            ("Must work Eastern time zone hours.", True),
            ("Applicants based on the East Coast are preferred.", True),
            ("Must reside in Washington or Oregon.", True),
        ):
            with self.subTest(description=description):
                self.assertEqual(matches_locations(*eligible_locations((remote,), description)), expected)

    def test_atlassian_role_requires_us_remote_or_washington_evidence(self):
        job = {"locations": ["Remote - Americas - Remote"]}
        self.assertIsNone(role_location(job))
        self.assertEqual(role_location({**job, "overview": "This position is remote in the United States."}),
                         "U.S. remote")
        self.assertIsNone(role_location({**job, "overview": "This role is based in Bengaluru."}))

    def test_hubspot_uses_official_posting_urls_by_job_id(self):
        example = "https://careers.hubspot.com/en/jobs/8175197/principal-software-engineer-breeze/"
        feed = {"data": {"jobs": [
            {"id": 8175197, "title": "Principal Software Engineer, Breeze", "location": {"name": "Remote - USA"}},
            {"id": 999, "title": "Software Engineer", "office": {"location": "Seattle, WA"}},
        ]}}
        sitemap = f"""<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">
            <url><loc>{example}</loc></url>
            <url><loc>https://elsewhere.example/en/jobs/8175197/wrong/</loc></url>
        </urlset>""".encode()
        with patch("src.adapters.hubspot.fetch_jobs", return_value=feed), patch(
            "src.adapters.hubspot.requests.get", return_value=MagicMock(content=sitemap),
        ):
            jobs = list(hubspot_jobs())
        self.assertEqual([job.id for job in jobs], ["8175197", "999"])
        self.assertEqual(jobs[0].url, example)
        self.assertEqual(jobs[0].locations, ("Remote - USA", ""))
        self.assertEqual(jobs[1].url, "https://careers.hubspot.com/en/jobs/999/job/")

    def test_workday_retries_rate_limited_search_posts_only_in_workday_sessions(self):
        with request_session() as session:
            self.assertFalse(session.get_adapter("https://").max_retries.is_retry("POST", 429))
        with workday_session("https://example.com", "jobs", "requests") as session:
            retry = session.get_adapter("https://").max_retries
            self.assertTrue(retry.is_retry("POST", 429))
            self.assertFalse(retry.is_retry("POST", 403))
            self.assertTrue(retry.respect_retry_after_header)

    def test_workday_preserves_the_first_pages_count(self):
        def posting(number):
            return {"externalPath": f"/job/Software-Engineer_{number}",
                    "bulletFields": ["0", str(number), "Full time"], "title": "Software Engineer"}

        responses = [
            {"facets": [{"facetParameter": "locations", "values": [{"id": "wa", "descriptor": "Seattle, WA"}]}]},
            {"total": 41, "jobPostings": [{"bulletFields": ["0"]}, *(posting(i) for i in range(1, 20))]},
            {"total": 0, "jobPostings": [posting(i) for i in range(20, 40)]},
            {"total": 0, "jobPostings": [posting(40)]},
        ]
        session = MagicMock()
        session.post.side_effect = [MagicMock(**{"json.return_value": response}) for response in responses]
        with patch("src.engineering_jobs.workday_session") as factory, patch("builtins.print") as log:
            factory.return_value.__enter__.return_value = session
            jobs = list(workday_jobs("tenant", "wd5", "board"))
        self.assertEqual([job.id for job in jobs], list(map(str, range(1, 41))))
        log.assert_called_once_with("[WARN] tenant returned 1 Workday row(s) with only a requisition ID.")
        self.assertEqual([call.kwargs["json"]["offset"] for call in session.post.call_args_list], [0, 0, 20, 40])

    def test_greenhouse_keeps_distinct_postings_with_one_requisition(self):
        response = MagicMock()
        response.json.return_value = {"jobs": [
            {"id": post_id, "internal_job_id": requisition_id, "title": "Software Engineer",
             "absolute_url": f"https://example.com/{post_id}", "location": {"name": "Seattle, WA"}}
            for post_id, requisition_id in ((100, 10), (101, 10), (102, 11))
        ]}
        with patch("src.engineering_jobs.request_session") as factory:
            factory.return_value.__enter__.return_value.get.return_value = response
            jobs = list(greenhouse_jobs("board", "internal_job_id"))
        self.assertEqual([job.id for job in jobs], ["100", "101", "102"])
        self.assertEqual([job.previous_ids for job in jobs], [(), (), ("11",)])

    def test_greenhouse_uses_amperitys_standalone_job_application(self):
        response = MagicMock()
        response.json.return_value = {"jobs": [{
            "id": 7931915, "title": "Lead Software Development Engineer",
            "absolute_url": "https://amperity.com/careers?gh_jid=7931915#openpositions",
            "location": {"name": "Seattle, WA"},
        }]}
        with patch("src.engineering_jobs.request_session") as factory:
            factory.return_value.__enter__.return_value.get.return_value = response
            job, = greenhouse_jobs("amperity", check_remote=True)
        self.assertEqual(job.id, "7931915")
        self.assertEqual(job.url, "https://job-boards.greenhouse.io/embed/job_app?for=amperity&token=7931915")

    def test_vercel_hybrid_and_unscoped_remote_wording_do_not_prove_us_remote(self):
        commute = "If you&rsquo;re located beyond that distance, the role is fully remote."
        options = "You will be located onsite, hybrid, or remote."
        response = MagicMock()
        response.json.return_value = {"jobs": [
            {"id": key, "title": "Software Engineer", "absolute_url": f"https://example.com/{key}",
             "location": {"name": location}, "content": description}
            for key, location, description in (
                ("cdn", "Hybrid - San Francisco, New York City", commute),
                ("platform", "Hybrid - San Francisco, New York City", options),
                ("remote", "Remote - United States", ""),
                ("seattle", "Seattle, WA", ""),
                ("backend", "Hybrid - San Francisco", "This is a hybrid role with 3 in-office days per week."),
                ("generic", "Hybrid - San Francisco", "In-office days apply even if the role is listed as remote."),
                ("outside_us", "Hybrid - London", commute),
                ("restricted", "Remote - United States", "Remote hiring excludes Washington."),
            )
        ]}
        with patch("src.engineering_jobs.request_session") as factory:
            factory.return_value.__enter__.return_value.get.return_value = response
            jobs = list(greenhouse_jobs("vercel", check_remote=True))
        self.assertEqual([job.id for job in jobs if matches_locations(*job.locations)],
                         ["remote", "seattle"])

    def test_greenhouse_and_ashby_apply_residence_requirements_by_default(self):
        northeast = "The candidate must reside in the Northeast part of the United States."
        eastern = "Location: Must reside in the Eastern Time Zone."
        greenhouse_posting = {
            "id": 8941364002, "title": "Solutions Architect", "absolute_url": "https://example.com/gitlab",
            "location": {"name": "Remote, United States"}, "content": f"<p>{northeast}</p>",
        }
        ashby_posting = {
            "id": "temporal", "title": "Senior Developer Success Engineer", "jobUrl": "https://example.com/temporal",
            "isListed": True, "isRemote": True, "location": "United States", "descriptionPlain": eastern,
        }
        for adapter, posting in ((greenhouse_jobs, greenhouse_posting), (ashby_jobs, ashby_posting)):
            with self.subTest(adapter=adapter.__name__), patch("src.engineering_jobs.request_session") as factory:
                session = factory.return_value.__enter__.return_value
                session.get.return_value.json.return_value = {"jobs": [posting]}
                job, = adapter("board")
                self.assertFalse(matches_locations(*job.locations))

    def test_home_office_requires_apple_to_list_a_compatible_location(self):
        def posting(job_id, place, home_office):
            return {
                "positionId": job_id, "postingTitle": "Software Engineer", "transformedPostingTitle": "software-engineer",
                "homeOffice": home_office, "locations": [{"name": place, "countryName": "United States of America"}],
            }

        rows = [
            [posting("wa", "Seattle", False)],
            [posting("ca", "Cupertino", True), posting("national", "United States of America", True)],
        ]
        with patch("src.adapters.apple.fetch_jobs", side_effect=[
            {"res": {"searchResults": batch, "totalRecords": len(batch)}} for batch in rows
        ]):
            self.assertEqual([job.id for job in apple_jobs()], ["wa", "national"])

    def test_ashby_respects_explicit_east_coast_restriction(self):
        response = MagicMock()
        response.json.return_value = {"jobs": [
            {"id": key, "title": title, "isListed": True, "isRemote": True,
             "location": "United States", "jobUrl": f"https://example.com/{key}"}
            for key, title in (
                ("east", "Staff Backend Engineer, Hub (East Coast)"),
                ("nationwide", "Senior Software Engineer, Infrastructure"),
                ("west", "Software Engineer, Platform (West Coast Preferred)"),
            )
        ]}
        with patch("src.engineering_jobs.request_session") as factory:
            factory.return_value.__enter__.return_value.get.return_value = response
            jobs = list(ashby_jobs("board"))
        self.assertEqual([job.id for job in jobs if matches_locations(*job.locations)], ["nationwide", "west"])

    def test_stripe_current_and_legacy_indexes_keep_secondary_offices(self):
        def encode(value):
            if isinstance(value, dict):
                return {"t": 10, "p": {"k": list(value), "v": [encode(v) for v in value.values()]}}
            if isinstance(value, list):
                return {"t": 9, "a": [encode(item) for item in value]}
            return {"t": 1 if isinstance(value, str) else 0, "s": value}

        data = {"filters": {"locations": [{"name": "London", "countryCode": "GB"},
                                         {"name": "Seattle", "countryCode": "US"}]},
                "listings": [{"greenhouseId": 123, "slug": "engineer", "title": "Engineer",
                              "locationIndices": [0, 1]}]}
        for name, payload in (
            ("__NAUTILUS_HYDRATION_DATA__", encode({"routes": [{"jobIndexData": data}]})),
            ("__NEXT_DATA__", {"props": {"pageProps": {"jobIndexData": data}}}),
        ):
            html = f'<script id="{name}" type="application/json">{json.dumps(payload)}</script>'
            with self.subTest(name=name), patch.object(stripe.requests, "get", return_value=MagicMock(text=html)):
                job, = stripe.collect_jobs()
                self.assertEqual((job.id, job.locations), ("123", ("Seattle",)))
                self.assertEqual(job.url, "https://stripe.com/careers/listing/engineer/123")
        with self.assertRaisesRegex(ValueError, "index was missing"):
            stripe.parse_index("<html></html>")

    def test_google_recovers_page_two_without_restarting_page_one(self):
        def page(n):
            link = f'<a aria-label="Learn more about Engineer" href="jobs/results/{n}-engineer"></a>'
            more = '<a aria-label="Go to next page" href="?page=2"></a>' if n == 1 else ""
            return MagicMock(text=f"<main>{link}{more}</main>")

        with patch("src.adapters.google.request_session") as factory, patch("src.adapters.google.sleep"), \
             patch("builtins.print") as log:
            session = factory.return_value.__enter__.return_value
            session.get.side_effect = [page(1), requests.Timeout("slow"), page(2)]
            self.assertEqual([job.id for job in google_jobs()], ["1", "2"])
            self.assertEqual([call.kwargs["params"]["page"] for call in session.get.call_args_list], [1, 2, 2])
            self.assertIn("page 2: slow", log.call_args.args[0])
            session.get.side_effect = [page(1), page(1), page(1)]
            with self.assertRaisesRegex(RuntimeError, "page 2: Repeated"):
                list(google_jobs())

    def test_google_follows_washington_search_pages(self):
        pages = [
            '<main><a aria-label="Learn more about Senior Software Engineer" '
            'href="jobs/results/123-senior-software-engineer?location=Washington,+USA"></a>'
            '<a aria-label="Go to next page" href="?page=2"></a></main>',
            '<main><a aria-label="Learn more about Cloud Platform Engineer" '
            'href="jobs/results/456-cloud-platform-engineer"></a></main>',
        ]
        with patch("src.adapters.google.request_session") as factory:
            session = factory.return_value.__enter__.return_value
            session.get.side_effect = [MagicMock(text=page) for page in pages]
            jobs = list(google_jobs())
        self.assertEqual([job.id for job in jobs], ["123", "456"])
        self.assertTrue(jobs[0].url.endswith("/jobs/results/123-senior-software-engineer"))
        self.assertEqual([call.kwargs["params"] for call in session.get.call_args_list], [
            {"location": f"{LABEL}, USA", "page": 1},
            {"location": f"{LABEL}, USA", "page": 2},
        ])

    def test_snap_checks_each_listed_office(self):
        jobs = parse_snap_results(
            '<main><table><tr><th>Role</th><th>Location</th></tr>'
            '<tr><td><a href="/job?id=Q123">Backend Engineer</a></td><td>Los Angeles; Bellevue</td></tr>'
            '<tr><td><a href="/job?id=Q456">Platform Engineer</a></td><td>Washington</td></tr>'
            '</table></main>'
        )
        self.assertEqual([job.id for job in jobs if matches_locations(*job.locations)], ["Q123"])


    def test_nested_workday_region_facet(self):
        response = {"facets": [{"facetParameter": "locationMainGroup", "values": [
            {"facetParameter": "locationRegionStateProvince", "values": [
                {"id": "wa", "descriptor": "Washington"},
                {"id": "ca", "descriptor": "California"},
            ]},
        ]}]}
        self.assertEqual(workday_location_ids(response, matches_locations, "locationRegionStateProvince"), ["wa"])

    def test_hpe_posting_uses_its_required_office(self):
        self.assertFalse(accepts_posting({
            "canApply": True,
            "jobDescription": "<p>Location: Hybrid schedule in our San Jose, CA. office.</p>",
        }))
        self.assertTrue(accepts_posting({
            "canApply": True,
            "jobDescription": "<p>Location: Hybrid schedule in our Seattle, WA office.</p>",
        }))

    def test_servicenow_uses_the_office_card_locations(self):
        jobs = list(parse_office_jobs(
            '<main><h1>Kirkland, WA</h1><div class="card-job">'
            '<h2><a href="/jobs/jbr0003517/security-engineer/">Security Engineer</a></h2>'
            '<span class="job-location-item">Santa Clara</span>'
            '<span class="job-location-item">Kirkland</span></div></main>'
        ))
        self.assertEqual(jobs[0].id, "jbr0003517")
        self.assertTrue(matches_locations(*jobs[0].locations))


    def test_servicenow_detail_uses_locations_from_the_posting_header(self):
        url = "https://careers.servicenow.com/jobs/jbr0001232/inference-software-engineer/"
        header = '<main><section class="hero-job"><h1>Inference Software Engineer</h1>'
        related = '</section><article><span class="job-location-item">Kirkland</span></article></main>'
        self.assertIsNone(parse_posting(
            header + '<span class="job-location-item">Santa Clara</span>' + related, url,
        ))
        job = parse_posting(header + '<span class="job-location-item">Kirkland</span>' + related, url)
        self.assertEqual(job.locations, ("Kirkland",))
        self.assertEqual(job.id, "jbr0001232")


if __name__ == "__main__":
    unittest.main()

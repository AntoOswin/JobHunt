import sys
import unittest
from pathlib import Path
from unittest.mock import MagicMock, patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from career_site_jobs import bytedance_jobs, disney_jobs, oracle_ce_jobs, taleo_jobs
from job_postings import Job, is_relevant_role, matches_locations


class CareerSiteTests(unittest.TestCase):
    def test_bytedance_uses_live_city_codes_and_preserves_the_posting_id(self):
        washington = {"en_name": "Seattle", "code": "seattle", "parent": {"en_name": "Washington"}}
        california = {"en_name": "San Jose", "code": "san-jose", "parent": {"en_name": "California"}}
        payloads = [
            {"city_list": [washington, california],
             "recruitment_type_list": [{"id": "1", "en_name": "Experienced"}, {"id": "2", "en_name": "Campus"}]},
            {"count": 2, "job_post_list": [{"id": "a", "title": "Software Engineer", "city_info": washington}]},
            {"count": 2, "job_post_list": [{"id": "b", "title": "Software Engineer", "city_info": washington}]},
            {"count": 0, "job_post_list": []},
        ]
        with patch("career_site_jobs.request_session") as factory:
            session = factory.return_value.__enter__.return_value
            session.post.side_effect = [
                MagicMock(**{"json.return_value": {"code": 0, "data": payload}}) for payload in payloads
            ]
            jobs = list(bytedance_jobs())

        self.assertEqual([job.id for job in jobs], ["a", "b"])
        self.assertEqual(jobs[1].url, "https://joinbytedance.com/search/b")
        self.assertEqual(session.post.call_args_list[1].kwargs["json"]["location_code_list"], ["seattle"])
        self.assertEqual(session.post.call_args_list[1].kwargs["json"]["recruitment_id_list"], ["1"])
        self.assertEqual(session.post.call_args_list[2].kwargs["json"]["offset"], 1)

    def test_taleo_fetches_the_next_page_and_keeps_requisition_links(self):
        base = "https://phf.tbe.taleo.net/phf02/ats/careers/v2/searchResults"
        rows = """
        <div class="oracletaleocwsv2-accordion-head-info">
          <h4><a class="viewJobLink" href="viewRequisition?org=COSTCO&amp;rid=11020">Software Engineer</a></h4>
          <div tabindex="0">Engineering</div><div tabindex="0">Issaquah (Seattle), WA</div>
        </div>
        """
        link = '<a href="?next&amp;rowFrom=10&currentTime=123">Next</a>'
        with patch("career_site_jobs.request_session") as factory:
            session = factory.return_value.__enter__.return_value
            session.get.side_effect = [
                MagicMock(url=base, content=(rows + link).encode()),
                MagicMock(url=base, content=rows.replace("11020", "11040").encode()),
            ]
            jobs = list(taleo_jobs("COSTCO", 51))

        self.assertEqual([job.id for job in jobs], ["11020", "11040"])
        self.assertEqual(session.get.call_args_list[1].args[0], base + "?next&rowFrom=10&currentTime=123")
        self.assertTrue(matches_locations(*jobs[0].locations))

    def test_disney_requires_evidence_for_a_remote_job_outside_washington(self):
        seattle = Job("1", "Software Engineer", "https://www.disneycareers.com/en/job/seattle/a", ("Seattle, WA",))
        california = Job("2", "Software Engineer", "https://www.disneycareers.com/en/job/glendale/b", ("Glendale, CA",))
        national = Job("3", "Software Engineer", "https://www.disneycareers.com/en/job/orlando/c", ("Orlando, FL",))
        with patch("career_site_jobs.disney_listing", side_effect=[[seattle], [california, national]]), patch(
            "career_site_jobs.request_session"
        ) as factory:
            session = factory.return_value.__enter__.return_value
            session.get.side_effect = [
                MagicMock(status_code=200, content=b"<main>Work with a remote team in Glendale.</main>"),
                MagicMock(status_code=200, content=b"<main>Work remotely from anywhere in the United States.</main>"),
            ]
            jobs = list(disney_jobs())
        self.assertEqual([job.id for job in jobs], ["1", "3"])
        self.assertTrue(matches_locations(*jobs[1].locations))

    def test_oracle_recruiting_only_treats_country_level_jobs_as_remote_when_marked(self):
        postings = [
            {"Id": "1", "Title": "Software Engineer", "PrimaryLocation": "United States", "WorkplaceTypeCode": "ORA_REMOTE"},
            {"Id": "2", "Title": "Software Engineer", "PrimaryLocation": "United States"},
            {"Id": "3", "Title": "Software Engineer", "PrimaryLocation": "Poland", "WorkplaceTypeCode": "ORA_REMOTE"},
            {"Id": "4", "Title": "Software Engineer", "PrimaryLocation": "Boston, MA",
             "secondaryLocations": [{"Name": "Bellevue, WA"}]},
        ]
        with patch("career_site_jobs.request_session") as factory:
            session = factory.return_value.__enter__.return_value
            session.get.return_value.json.return_value = {
                "items": [{"TotalJobsCount": len(postings), "requisitionList": postings}],
            }
            jobs = list(oracle_ce_jobs("https://careers.example", "CX_1"))

        self.assertEqual([job.id for job in jobs if matches_locations(*job.locations)], ["1", "4"])
        self.assertEqual(jobs[0].url, "https://careers.example/hcmUI/CandidateExperience/en/sites/CX_1/job/1")

    def test_unrelated_titles_with_engineering_keywords_are_excluded(self):
        self.assertFalse(is_relevant_role("Strategic Finance Lead, Product & Engineering"))
        self.assertFalse(is_relevant_role("Developer Evangelist"))
        self.assertTrue(is_relevant_role("Senior Software Engineer, Developer Productivity"))

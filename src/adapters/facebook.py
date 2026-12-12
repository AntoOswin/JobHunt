import json
import re

import requests

from src.region import CALIFORNIA
from src.job_postings import Job


SITE_URL = "https://www.metacareers.com"

BASE_URL = f"{SITE_URL}/api/graphql/"

JOB_SEARCH_URL = f"{SITE_URL}/jobsearch/"

JOB_URL = f"{SITE_URL}/profile/job_details/{{job_id}}"

SEARCH_OFFICES = [
    "Menlo Park, CA", "San Francisco, CA", "Sunnyvale, CA", "Fremont, CA",
    "Burlingame, CA", "Los Angeles, CA", "Irvine, CA", "Remote, US",
] if CALIFORNIA else ["Seattle, WA", "Bellevue, WA", "Redmond, WA", "Remote, US"]

SEARCH_ROLE = "Full time employment"

QUERY_NAME = "CareersJobSearchResultsDataQuery"

QUERY_ID = "40084319704492118"

def fetch_jobs():
    referer_params = {"q": "", "roles[0]": SEARCH_ROLE, "sort_by_new": "true"}
    referer_params.update({f"offices[{i}]": office for i, office in enumerate(SEARCH_OFFICES)})
    with requests.Session() as session:
        page = session.get(JOB_SEARCH_URL, params=referer_params, timeout=20)
        page.raise_for_status()
        token = re.search(r'"LSD",\[\],\{"token":"([^"]+)"', page.text)
        if not token:
            raise ValueError("Meta public job search did not provide a request token")
        token = token.group(1)
        variables = {
            "isLoggedIn": False,
            "viewasUserID": None,
            "search_input": {
                "q": "",
                "offices": SEARCH_OFFICES,
                "roles": [SEARCH_ROLE],
                "sort_by_new": True,
                "results_per_page": None,
                "is_remote_only": False,
            },
        }
        response = session.post(
            BASE_URL,
            data={
                "__a": "1", "__user": "0", "av": "0", "lsd": token,
                "fb_api_caller_class": "RelayModern", "fb_api_req_friendly_name": QUERY_NAME,
                "variables": json.dumps(variables), "doc_id": QUERY_ID, "server_timestamps": "true",
            },
            headers={"X-FB-LSD": token, "Origin": SITE_URL, "Referer": page.url, "X-FB-Friendly-Name": QUERY_NAME},
            timeout=20,
        )
        response.raise_for_status()
        return response.json()


def collect_jobs():
    results = fetch_jobs()["data"]["job_search_with_featured_jobs_v2"]
    for job in results["all_jobs"]:
        job_id = str(job["id"])
        yield Job(job_id, job["title"], JOB_URL.format(job_id=job_id), tuple(job.get("locations") or []))

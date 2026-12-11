import requests
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collectors import main
from job_locations import washington_eligible_locations
from job_postings import Job, matches_locations


API_URL = "https://jobs.apple.com/api/v1/search"

POST_BODY = {
    "query": "", "locale": "en-us", "sort": "newest",
    "format": {"longDate": "MMMM D, YYYY", "mediumDate": "MMM D, YYYY"},
}

HEADERS = {"Content-Type": "application/json"}

def fetch_jobs(post_body):
    resp = requests.post(API_URL, headers=HEADERS, json=post_body, timeout=20)
    resp.raise_for_status()
    return resp.json()


def collect_jobs():
    for filters, scope in (
        ({"locations": ["postLocation-state1000"]}, "Washington listed"),
        ({"locations": ["postLocation-USA"], "homeOffice": True}, "U.S. remote"),
    ):
        page = 1
        found = 0
        previous_ids = set()
        while True:
            data = fetch_jobs({**POST_BODY, "filters": filters, "page": page})["res"]
            jobs = data["searchResults"]
            if not jobs:
                break
            ids = {job["positionId"] for job in jobs}
            if ids == previous_ids:
                raise ValueError(f"Apple repeated page {page}")
            previous_ids = ids
            for job in jobs:
                if filters.get("homeOffice"):
                    if not job.get("homeOffice"):
                        continue
                    # A home-office job can still require a specific city. Use the posting's actual locations.
                    places = [place.get("name") or "" for place in job.get("locations") or ()]
                    places = [
                        f"{place} (Remote)" if place.casefold() in {"united states", "united states of america"} else place
                        for place in places
                    ]
                    if not matches_locations(*washington_eligible_locations(places, job.get("jobSummary") or "")):
                        continue
                job_id = str(job["positionId"])
                slug = job["transformedPostingTitle"]
                yield Job(job_id, job["postingTitle"], f"https://jobs.apple.com/en-us/details/{job_id}/{slug}", scope=scope)
            found += len(jobs)
            if found >= data["totalRecords"]:
                break
            page += 1


if __name__ == "__main__":
    main("apple")

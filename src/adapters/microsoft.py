from urllib.parse import urljoin

from src.region import CODE, LABEL
from src.engineering_jobs import request_session
from src.job_postings import Job
from src.job_locations import in_state, matches_location

SEARCH_URL = "https://apply.careers.microsoft.com/api/pcsx/search"
US_LOCATIONS = (
    "united states", "usa", "us",
    "united states, multiple locations, multiple locations",
)


def is_relevant_location(job):
    locations = job.get("locations") or []
    if any(in_state(location) for location in locations):
        return True
    return job.get("workLocationOption") == "remote" and (
        any(location.strip().lower() in US_LOCATIONS for location in locations)
        or any(matches_location(location) for location in locations if location.strip().lower() != "remote")
    )


def search_jobs(session, query, *, profession=None, sort_by=None):
    params = {
        "domain": "microsoft.com",
        "query": query.lower(),
        "location": f"{LABEL}, United States",
        "start": 0,
    }
    if profession:
        params["filter_profession"] = profession
    if sort_by:
        params["sort_by"] = sort_by

    start = 0
    seen = set()
    while True:
        response = session.get(
            SEARCH_URL,
            params={**params, "start": start},
            timeout=20,
        )
        response.raise_for_status()
        data = response.json()["data"]
        jobs = data["positions"]
        if not jobs:
            return
        ids = {job["id"] for job in jobs}
        if ids <= seen:
            raise ValueError("Microsoft repeated a page of job results")
        for job in jobs:
            if job["id"] not in seen and is_relevant_location(job):
                yield job
        seen.update(ids)
        start += len(jobs)
        if start >= data["count"]:
            return


def collect_jobs():
    base_url = "https://apply.careers.microsoft.com"
    with request_session() as session:
        for job in search_jobs(session, "software engineering", sort_by="timestamp"):
            yield Job(
                str(job["id"]), job["name"], urljoin(base_url, job["positionUrl"]),
                previous_ids=(str(job.get("displayJobId") or job["id"]),),
                scope=f"{CODE} or eligible U.S. remote",
            )

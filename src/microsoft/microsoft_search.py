from pathlib import Path
import sys

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from job_locations import is_washington, matches_location

SEARCH_URL = "https://apply.careers.microsoft.com/api/pcsx/search"
US_LOCATIONS = (
    "united states", "usa", "us",
    "united states, multiple locations, multiple locations",
)


def is_relevant_location(job):
    locations = job.get("locations") or []
    if any(is_washington(location) for location in locations):
        return True
    return job.get("workLocationOption") == "remote" and (
        any(location.strip().lower() in US_LOCATIONS for location in locations)
        or any(matches_location(location) for location in locations if location.strip().lower() != "remote")
    )


def search_jobs(session, query, *, profession=None, sort_by=None):
    params = {
        "domain": "microsoft.com",
        "query": query.lower(),
        "location": "Washington, United States",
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


def report_new_ids(queries, keep_job, history_name, *, save_history=False):
    history = Path("output", "washington", "microsoft", history_name)
    existing_ids = set(history.read_text(encoding="utf-8").splitlines()) if history.exists() else set()
    with requests.Session() as session:
        job_ids = {
            str(job.get("displayJobId") or job["id"])
            for query in queries
            for job in search_jobs(session, query)
            if keep_job(job)
        }
    new_ids = sorted(job_ids - existing_ids)
    if not new_ids:
        print("No new job IDs found.")
        return
    print("New job IDs found:")
    print("\n".join(new_ids))
    if save_history:
        history.parent.mkdir(parents=True, exist_ok=True)
        with history.open("a", encoding="utf-8") as stream:
            stream.writelines(f"{job_id}\n" for job_id in new_ids)

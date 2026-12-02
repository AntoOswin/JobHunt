import argparse
from dataclasses import dataclass
import json
from pathlib import Path
import re
from urllib.parse import urljoin

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from job_locations import is_us_remote, is_washington, workday_location_ids
from microsoft.microsoft_search import search_jobs as microsoft_search


US_OR_GLOBAL = re.compile(
    r"\b(?:us|u\.s|usa|united states|americas|north america|"
    r"global|worldwide|nationwide|west coast)\b", re.IGNORECASE
)
TECHNICAL_ROLE = re.compile(
    r"\b(?:software|back[- ]?end|full[- ]?stack|platform|infrastructure|"
    r"reliability|sre|devops|cloud|compute|observability|monitoring|telemetry|"
    r"deployment|automation|network(?:ing)?|systems?|distributed|alerts|developer productivity)\b",
    re.IGNORECASE,
)
ENGINEERING_TITLE = re.compile(r"\b(?:engineer|developer|sre)\b", re.IGNORECASE)
OTHER_ROLE = re.compile(
    r"\b(?:intern(?:ship)?|manager|director|vp|principal|distinguished|"
    r"sales|solutions|support|customer success|technical marketing|evangelist|"
    r"product strategy|embedded|hardware|electrical|mechanical|facilities|optics)\b",
    re.IGNORECASE,
)


@dataclass(frozen=True)
class Job:
    id: str
    title: str
    url: str


def matches_board_location(*locations):
    for location in locations:
        for place in re.split(r"\s*[;/|\n]\s*", location or ""):
            if is_washington(place) or (US_OR_GLOBAL.search(place) and is_us_remote(place)):
                return True
    return False


def is_target_role(title):
    return bool(ENGINEERING_TITLE.search(title) and TECHNICAL_ROLE.search(title) and not OTHER_ROLE.search(title))


def greenhouse_jobs(session, board):
    url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs"
    response = session.get(url, timeout=15)
    response.raise_for_status()
    for job in response.json()["jobs"]:
        if matches_board_location(job["location"]["name"]):
            yield Job(str(job["id"]), job["title"], job["absolute_url"])


def ashby_jobs(session, board):
    url = f"https://api.ashbyhq.com/posting-api/job-board/{board}"
    response = session.get(url, timeout=15)
    response.raise_for_status()
    for job in response.json()["jobs"]:
        if not job["isListed"] or job.get("employmentType") != "FullTime":
            continue
        locations = [job["location"], *(item["location"] for item in job["secondaryLocations"])]
        if matches_board_location(*locations):
            yield Job(job["id"], job["title"], job["jobUrl"])


def workday_jobs(session, tenant, host, board, keyword=""):
    base_url = f"https://{tenant}.{host}.myworkdayjobs.com"
    api_url = f"{base_url}/wday/cxs/{tenant}/{board}/jobs"
    page_size = 20

    def fetch_page(offset, facets):
        response = session.post(
            api_url,
            json={"appliedFacets": facets, "limit": page_size, "offset": offset, "searchText": keyword},
            timeout=15,
        )
        response.raise_for_status()
        return response.json()

    locations = workday_location_ids(fetch_page(0, {}))
    if not locations:
        return
    facets = {"locations": locations}
    offset = 0
    seen_paths = set()
    while True:
        page = fetch_page(offset, facets)
        for job in page["jobPostings"]:
            path = job["externalPath"]
            if path in seen_paths:
                continue
            seen_paths.add(path)
            ids = job.get("bulletFields") or []
            job_id = ids[-1] if ids else path
            yield Job(job_id, job["title"], f"{base_url}/en-US/{board}{path}")
        offset += len(page["jobPostings"])
        if offset >= page["total"] or not page["jobPostings"]:
            return


def microsoft_jobs(session):
    base_url = "https://apply.careers.microsoft.com"
    for job in microsoft_search(session, "software engineering", profession="software engineering", sort_by="timestamp"):
        yield Job(str(job["id"]), job["name"], urljoin(base_url, job["positionUrl"]))


BOARDS = {
    "f5": (workday_jobs, "ffive", "wd5", "f5jobs", "software"),
    "openai": (ashby_jobs, "openai"),
    "coreweave": (greenhouse_jobs, "coreweave"),
    "crusoe": (ashby_jobs, "crusoe"),
    "temporal": (ashby_jobs, "temporal"),
    "grafana": (greenhouse_jobs, "grafanalabs"),
    "flexe": (greenhouse_jobs, "flexe"),
    "springhealth": (ashby_jobs, "deaa6ad2-d184-436b-b69e-17f761da1d94"),
    "tmobile": (workday_jobs, "tmobile", "wd1", "External", "software"),
    "expedia": (workday_jobs, "expedia", "wd108", "search"),
    "gitlab": (greenhouse_jobs, "gitlab"),
    "microsoft": (microsoft_jobs,),
}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("board", choices=BOARDS)
    board = parser.parse_args().board

    output_file = Path(f"{board}_engineering_last_results.txt")
    visited_file = Path(f"{board}_engineering_jobs_visited.json")
    visited = set(json.loads(visited_file.read_text(encoding="utf-8"))) if visited_file.exists() else set()
    fetch_jobs, *args = BOARDS[board]
    with requests.Session() as session:
        session.mount("https://", HTTPAdapter(max_retries=Retry(
            total=2, status_forcelist=(429, 502, 503, 504), backoff_factor=0.5,
        )))
        jobs = {job.id: job for job in fetch_jobs(session, *args) if is_target_role(job.title)}

    lines = [
        f"{' '.join(job.title.split())} : {job.url}"
        for job in jobs.values() if job.id not in visited
    ]
    output_file.write_text("\n".join(lines) if lines else "No new jobs found.", encoding="utf-8")
    visited_file.write_text(json.dumps(sorted(visited | jobs.keys()), indent=2), encoding="utf-8")
    print(f"{board}: {len(lines)} new jobs from {len(jobs)} matching postings")


if __name__ == "__main__":
    main()

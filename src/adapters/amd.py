import re

import requests

from src.career_response import CareerBoardUnavailable
from src.job_postings import Job


BASE_URL = "https://careers.amd.com/api/jobs?country=United%20States&page=1&sortBy=posted_date&descending=true&limit=100&internal=false"

PAGE_LIMIT = 100

JOB_URL = "https://careers.amd.com/careers-home/jobs/{job_id}?lang=en-us"

def fetch_jobs(page):
    url = re.sub(r"page=\d+", f"page={page}", BASE_URL)
    try:
        response = requests.get(url, timeout=(8, 20))
    except requests.ConnectTimeout as exc:
        raise CareerBoardUnavailable("AMD careers did not accept a connection. Try again later.") from exc
    response.raise_for_status()
    return response.json()


def collect_jobs():
    page = 1
    while True:
        records = fetch_jobs(page)["jobs"]
        for record in records:
            job = record["data"]
            job_id = job.get("req_id")
            if job_id:
                locations = (
                    job.get("full_location") or "",
                    job.get("location_name") or "",
                    job.get("state") or "",
                )
                yield Job(str(job_id), job["title"], JOB_URL.format(job_id=job_id), locations)
        if len(records) < PAGE_LIMIT:
            return
        page += 1

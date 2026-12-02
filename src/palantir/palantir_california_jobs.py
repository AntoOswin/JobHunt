import requests
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collectors import main
from job_postings import Job


BASE_URL = "https://www.palantir.com/api/lever/v1/postings?state=published"

JOB_URL_TEMPLATE = "https://jobs.lever.co/palantir/{id}/apply"

def fetch_jobs(cursor=None):
    url = f"{BASE_URL}&offset={cursor}" if cursor else BASE_URL
    resp = requests.get(url, timeout=20)
    resp.raise_for_status()
    return resp.json()


def collect_jobs():
    cursor = None
    cursors = set()
    while True:
        payload = fetch_jobs(cursor)
        for job in payload["data"]:
            fields = job.get("categories") or {}
            locations = [fields.get("location") or "", *fields.get("allLocations", [])]
            if job.get("workplaceType") == "remote":
                locations = [f"{name} (Remote)" if name.lower() == "united states" else name for name in locations]
            job_id = str(job["id"])
            yield Job(job_id, job["text"], JOB_URL_TEMPLATE.format(id=job_id), tuple(locations))
        if not payload.get("hasNext"):
            return
        cursor = payload["next"]
        if not cursor or cursor in cursors:
            raise ValueError("Palantir returned an invalid pagination cursor")
        cursors.add(cursor)


if __name__ == "__main__":
    main("palantir")

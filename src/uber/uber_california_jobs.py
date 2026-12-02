from urllib.parse import urljoin

import requests
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collectors import main
from job_postings import Job


SITE_URL = "https://jobs.uber.com"

URL = f"{SITE_URL}/api/jobs/search/"

PAGE_LIMIT = 100

def fetch_jobs(query, page):
    print(f"Fetching Uber jobs for {query} (page {page})...")
    response = requests.get(
        URL, params={"search": query, "page": page, "pagesize": PAGE_LIMIT}, timeout=20
    )
    response.raise_for_status()
    return response.json()


def collect_jobs():
    first = fetch_jobs("", 1)
    for page in range(1, first["totalPages"] + 1):
        data = first if page == 1 else fetch_jobs("", page)
        for job in data["jobs"]:
            locations = []
            for location in job.get("Locations") or []:
                if location.get("Country") not in {"United States", "USA", "US"}:
                    continue
                city = location.get("City") or ""
                region = location.get("Region") or ""
                if not city and not region and job.get("Remote"):
                    locations.append("United States (Remote)")
                else:
                    locations.append(", ".join(part for part in (city, region) if part))
            job_id = str(job["Id"])
            urls = job.get("Urls") or []
            path = next((item["Url"] for item in urls if item.get("IsDefault")), f"/en/jobs/{job_id}/")
            yield Job(job_id, job["Title"], urljoin(SITE_URL, path), tuple(locations))


if __name__ == "__main__":
    main("uber")

from pathlib import Path
import re
import sys
from urllib.parse import urlsplit
from xml.etree import ElementTree

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collectors import main
from job_postings import Job


BASE_URL = "https://wtcfns.hubspot.com/careers/graphql"

PAYLOAD = {"operationName": "Jobs", "variables": {"departmentIds": [],
                                                  "officeIds": [], "languages": ["English"],
                                                  "roleTypes": []},
           "query": "query Jobs($departmentIds: [Int], $officeIds: [Int], $languages: [String], $roleTypes: [String], $searchQuery: String) {\n  jobs(departmentIds: $departmentIds, officeIds: $officeIds, languages: $languages, roleTypes: $roleTypes, searchQuery: $searchQuery) {\n    id\n    title\n    department {\n      name\n      id\n      __typename\n    }\n    office {\n      id\n      location\n      __typename\n    }\n    location {\n      name\n      __typename\n    }\n    __typename\n  }\n}\n"}

CAREERS_HOST = "careers.hubspot.com"
SITEMAP_URL = f"https://{CAREERS_HOST}/en/jobs/sitemap.xml"
POSTING_PATH = re.compile(r"/en/jobs/(\d+)/[^/]+/?")

def fetch_jobs():
    resp = requests.post(BASE_URL, json=PAYLOAD, timeout=20)
    resp.raise_for_status()
    return resp.json()


def posting_urls():
    response = requests.get(SITEMAP_URL, timeout=20)
    response.raise_for_status()
    sitemap = ElementTree.fromstring(response.content)
    urls = {}
    for node in sitemap.findall(".//{*}loc"):
        url = (node.text or "").strip()
        parts = urlsplit(url)
        match = POSTING_PATH.fullmatch(parts.path)
        if parts.scheme == "https" and parts.netloc == CAREERS_HOST and match:
            urls[match[1]] = url
    return urls


def collect_jobs():
    jobs = fetch_jobs()["data"]["jobs"]
    if not jobs:
        return
    urls = posting_urls()
    for job in jobs:
        job_id = str(job["id"])
        locations = ((job.get("location") or {}).get("name") or "", (job.get("office") or {}).get("location") or "")
        # The feed and sitemap can update separately. HubSpot's detail page routes by job ID.
        url = urls.get(job_id, f"https://{CAREERS_HOST}/en/jobs/{job_id}/job/")
        yield Job(job_id, job["title"], url, locations)


if __name__ == "__main__":
    main("hubspot")

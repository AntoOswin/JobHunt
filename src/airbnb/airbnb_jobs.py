import html
import re
from copy import deepcopy
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collectors import main
from job_locations import is_washington
from job_postings import Job


BASE_URL = "https://careers.airbnb.com/positions/?_jobs_sort=updated_at"

PAYLOAD = {
    "action": "facetwp_refresh",
    "data": {
        "facets": {
            "jobs_total": [],
            "search_input": "",
            "departments": [],
            "offices": [],
            "workplace_type": [],
            "jobs_pager": [],
            "jobs_sort": ["updated_at"],
            "jobs_pagination": []
        },
        "frozen_facets": {"jobs_sort": "hard"},
        "http_params": {
            "get": {"_jobs_sort": "updated_at"},
            "uri": "positions",
            "url_vars": [],
            "lang": "en"
        },
        "template": "wp",
        "extras": {"sort": "default"},
        "soft_refresh": 0,
        "is_bfcache": 1,
        "first_load": 0,
        "paged": 1
    }
}

def fetch_jobs(page, offices=(), workplace_types=()):
    payload = deepcopy(PAYLOAD)
    payload["data"]["facets"]["offices"] = list(offices)
    payload["data"]["facets"]["workplace_type"] = list(workplace_types)
    payload["data"]["paged"] = page
    response = requests.post(BASE_URL, json=payload, timeout=20)
    response.raise_for_status()
    return response.json()

def extract_jobs_from_template(template_html):
    # Unescape HTML entities
    clean_html = html.unescape(template_html)
    soup = BeautifulSoup(clean_html, "html.parser")
    jobs = []
    for link in soup.select(".job-list a[href]"):
        match = re.search(r"/positions/(\d+)/", link["href"])
        if match:
            jobs.append({"id": match.group(1), "name": link.get_text(strip=True), "link": link["href"]})
    return jobs

def search_jobs(offices, workplace_types=()):
    first_page = fetch_jobs(1, offices, workplace_types)
    total_pages = int(first_page["settings"]["pager"]["total_pages"])
    jobs = extract_jobs_from_template(first_page["template"])
    for page in range(2, total_pages + 1):
        response = fetch_jobs(page, offices, workplace_types)
        jobs.extend(extract_jobs_from_template(response["template"]))
    return jobs


def collect_jobs():
    data = fetch_jobs(1)
    options = BeautifulSoup(data["facets"]["offices"], "html.parser")
    offices = [
        option["value"] for option in options.select("option[value]")
        if is_washington(option.get_text(strip=True))
    ]
    if offices:
        for job in search_jobs(offices):
            yield Job(job["id"], job["name"], urljoin(BASE_URL, job["link"]), scope="Washington listed")
    remote_offices = [
        option["value"] for option in options.select("option[value]")
        if re.search(r"united states|\busa?\b", option.get_text(strip=True), re.IGNORECASE)
    ]
    for job in search_jobs(remote_offices or ["united-states"], ["live-and-work-anywhere"]):
        yield Job(job["id"], job["name"], urljoin(BASE_URL, job["link"]), scope="U.S. remote")


if __name__ == "__main__":
    main("airbnb")

import requests
import json
import os
import re
import html
from copy import deepcopy
from pathlib import Path
import sys
from datetime import datetime
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from job_locations import is_washington

# Constants
BASE_URL = "https://careers.airbnb.com/positions/?_jobs_sort=updated_at"
VISITED_FILE = "./airbnb_jobs_visited.json"
RESULTS_FILE = "./airbnb_last_results.txt"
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

def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data if isinstance(data, dict) else {}

def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)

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


def main():
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())
    available = fetch_jobs(1)
    office_options = BeautifulSoup(available["facets"]["offices"], "html.parser")
    washington_offices = [
        option["value"] for option in office_options.select("option[value]")
        if is_washington(option.get_text(strip=True))
    ]
    all_jobs = search_jobs(["united-states"], ["live-and-work-anywhere"])
    if washington_offices:
        all_jobs.extend(search_jobs(washington_offices))
    all_jobs = list({job["id"]: job for job in all_jobs}.values())

    # Deduplicate by job id
    current_job_ids = {job["id"] for job in all_jobs}
    new_job_ids = current_job_ids - visited_ids
    new_jobs = [job for job in all_jobs if job["id"] in new_job_ids]

    output_lines = []
    if not new_jobs:
        output_lines.append("No new jobs found.")
    else:
        for job in new_jobs:
            line = f"{job['name']} : {job['link']}"
            print(line)
            output_lines.append(line)
    with open(RESULTS_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(output_lines))

    # Update visited with new job IDs
    now = datetime.now().isoformat()
    for job_id in current_job_ids:
        if job_id not in visited:
            visited[job_id] = {"visited": now}
    save_visited(VISITED_FILE, visited)

if __name__ == "__main__":
    main()
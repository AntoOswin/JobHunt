import requests
import json
import os
import re
import html
from bs4 import BeautifulSoup

# Constants
BASE_URL = "https://careers.airbnb.com/positions/?_jobs_sort=updated_at"
VISITED_FILE = "./airbnb_jobs_visited.json"
RESULTS_FILE = "./airbnb_last_results.txt"
PAGE_LIMIT = 10  # Airbnb returns 10 jobs per page (see airbnb_jobs_response.json)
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

def load_previous_jobs(filepath):
    if not os.path.exists(filepath):
        return set()
    with open(filepath, "r", encoding="utf-8") as f:
        return set(json.load(f))

def save_visited(filepath, job_ids):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(list(job_ids), f, indent=2)

def fetch_jobs(page):
    payload = PAYLOAD.copy()
    payload["data"] = dict(PAYLOAD["data"])  # shallow copy
    payload["data"]["paged"] = page
    response = requests.post(BASE_URL, headers={"Content-Type": "application/json"}, json=payload)
    response.raise_for_status()
    return response.json()

def extract_jobs_from_template(template_html):
    # Unescape HTML entities
    clean_html = html.unescape(template_html)
    soup = BeautifulSoup(clean_html, "html.parser")
    jobs = []
    for h3 in soup.find_all("h3", class_="text-size-4"):
        a = h3.find("a", href=True)
        if a:
            match = re.search(r'/positions/(\d+)/', a['href'])
            if match:
                job_id = match.group(1)
                job_name = a.get_text(strip=True)
                job_link = a['href']
                jobs.append({"id": job_id, "name": job_name, "link": job_link})
    return jobs

def main():
    previous_job_ids = load_previous_jobs(VISITED_FILE)
    all_jobs = []
    page = 1

    # First request to get total pages
    first_response = fetch_jobs(page)
    total_pages = int(first_response.get("settings", {}).get("pager", {}).get("total_pages", 1))
    jobs = extract_jobs_from_template(first_response.get("template", ""))
    all_jobs.extend(jobs)

    # Paginate through all pages
    for page in range(2, total_pages + 1):
        resp = fetch_jobs(page)
        jobs = extract_jobs_from_template(resp.get("template", ""))
        all_jobs.extend(jobs)

    # Deduplicate by job id
    current_job_ids = {job["id"] for job in all_jobs}
    new_job_ids = current_job_ids - previous_job_ids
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

    # Save the latest visited job IDs
    save_visited(VISITED_FILE, current_job_ids)

if __name__ == "__main__":
    main()
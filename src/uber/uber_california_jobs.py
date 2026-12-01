import requests
import json
import os
from urllib.parse import urljoin
from datetime import datetime

# Constants
SITE_URL = "https://jobs.uber.com"
URL = f"{SITE_URL}/api/jobs/search/"
VISITED_FILE = "uber_california_jobs_visited.json"
OUTPUT_FILE = "uber_california_last_results.txt"
PAGE_LIMIT = 50

def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data if isinstance(data, dict) else {}

def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)

def fetch_jobs(query, page):
    print(f"Fetching Uber jobs for {query} (page {page})...")
    response = requests.get(
        URL, params={"search": query, "page": page, "pagesize": PAGE_LIMIT}, timeout=20
    )
    response.raise_for_status()
    return response.json()


def is_relevant_job(job):
    title = job["Title"].lower()
    if not any(keyword in title for keyword in ("software", "developer")):
        return False
    if "Engineer" not in (job.get("Teams") or []):
        return False
    for location in job.get("Locations") or []:
        if location.get("Country") != "United States":
            continue
        if location.get("Region") == "Washington" or (
            job.get("Remote") and not location.get("Region") and not location.get("City")
        ):
            return True
    return False


def main():
    print("Loading visited job IDs...")
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())

    all_jobs = {}
    for query in ("software", "developer"):
        data = fetch_jobs(query, 1)
        all_jobs.update((job["Id"], job) for job in data["jobs"])
        for page in range(2, data["totalPages"] + 1):
            data = fetch_jobs(query, page)
            all_jobs.update((job["Id"], job) for job in data["jobs"])

    new_jobs = [
        job for job_id, job in all_jobs.items()
        if str(job_id) not in visited_ids and is_relevant_job(job)
    ]
    print(f"Found {len(new_jobs)} new relevant job(s).")

    # Build output
    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        for job in new_jobs:
            job_id = str(job["Id"])
            title = job["Title"]
            urls = job.get("Urls") or []
            path = next((item["Url"] for item in urls if item.get("IsDefault")), f"/en/jobs/{job_id}/")
            link = urljoin(SITE_URL, path)
            line = f"{title} : {link}"
            print(line)
            output_lines.append(line)

    # Write results file
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(output_lines))
    print(f"Results written to {OUTPUT_FILE}")

    # Update visited with all relevant jobs (new ones)
    now = datetime.now().isoformat()
    for job in new_jobs:
        job_id = str(job["Id"])
        visited[job_id] = {"visited": now}
    save_visited(VISITED_FILE, visited)
    print(f"Visited file updated with {len(new_jobs)} new job(s).")
    print("Done.")

if __name__ == "__main__":
    main()

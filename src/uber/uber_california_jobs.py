import requests
import json
import os
import re
import math
from datetime import datetime

# Constants
JOB_URL = "https://www.uber.com/global/en/careers/list/"
URL = "https://www.uber.com/api/loadSearchJobsResults?localeCode=en"
BODY = {"limit":10,"page":0,"params":{"department":["Engineering"],"lineOfBusinessName":[],"location":[{"country":"USA","region":"California","city":"San Francisco"},{"country":"USA","region":"California","city":"Sunnyvale"},{"country":"USA","region":"California","city":"Los Angeles"}],"programAndPlatform":[],"team":[]}}
RESPONSE_FILE = "uber_california_jobs_response.json"
VISITED_FILE = "uber_california_jobs_visited.json"
OUTPUT_FILE = "uber_california_last_results.txt"
PAGE_LIMIT = 10

def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data if isinstance(data, dict) else {}

def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)

HEADERS = {
    "Content-Type": "application/json",
    "x-csrf-token": "x",
    "referer": "https://www.uber.com/us/en/careers/list/?department=Engineering&location=USA-California-San%20Francisco&location=USA-California-Sunnyvale&location=USA-California-Los%20Angeles",
    "origin": "https://www.uber.com",
    "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36 Edg/144.0.0.0",
}

def fetch_jobs(page):
    print(f"Fetching jobs from API (page {page})...")
    body = json.loads(json.dumps(BODY))
    body["page"] = page
    resp = requests.post(URL, headers=HEADERS, json=body)
    resp.raise_for_status()
    return resp.json()

def is_relevant_job(title):
    title_lower = title.lower()
    return "software" in title_lower or "developer" in title_lower

def main():
    print("Loading visited job IDs...")
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())

    all_jobs = []
    page = 0

    # First request to get total results and first page
    response = fetch_jobs(page)
    data = response.get("data", {})
    results = data.get("results", [])
    total_results = data.get("totalResults", {}).get("low", 0)
    total_pages = math.ceil(total_results / PAGE_LIMIT)
    print(f"Total results: {total_results}, Total pages: {total_pages}")
    all_jobs.extend(results)

    # Paginate through remaining pages
    for page in range(1, total_pages):
        response = fetch_jobs(page)
        results = response.get("data", {}).get("results", [])
        if not results:
            print(f"No more results at page {page}, stopping.")
            break
        all_jobs.extend(results)

    print(f"Fetched {len(all_jobs)} total jobs across {total_pages} page(s).")

    # Filter for relevant titles and new jobs
    new_jobs = []
    for job in all_jobs:
        job_id = str(job.get("id", ""))
        title = job.get("title", "")
        if is_relevant_job(title) and job_id not in visited_ids:
            new_jobs.append(job)

    print(f"Found {len(new_jobs)} new relevant job(s).")

    # Build output
    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        for job in new_jobs:
            job_id = str(job["id"])
            title = job["title"]
            link = f"{JOB_URL}{job_id}"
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
        job_id = str(job["id"])
        visited[job_id] = {"visited": now}
    save_visited(VISITED_FILE, visited)
    print(f"Visited file updated with {len(new_jobs)} new job(s).")
    print("Done.")

if __name__ == "__main__":
    main()
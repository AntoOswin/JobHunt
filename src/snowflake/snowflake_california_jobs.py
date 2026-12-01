import requests
import json
import os
import re
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from job_locations import matches_location

# Constants
URL = "https://careers.snowflake.com/widgets"
BODY = {"lang":"en_us","deviceType":"desktop","country":"us","pageName":"search-results","ddoKey":"refineSearch","sortBy":"","subsearch":"","from":0,"jobs":True,"counts":True,"all_fields":["category","region","location","remote","jobLevel"],"size":100,"clearAll":False,"jdsource":"facets","isSliderEnable":False,"pageId":"page11","siteType":"external","keywords":"","global":True,"selected_fields":{"category":["Engineering"],"region":["Americas"]},"locationData":{}}
VISITED_FILE = "snowflake_california_jobs_visited.json"
OUTPUT_FILE = "snowflake_california_last_results.txt"
TITLE_PATTERN = re.compile(r"software|engineer|developer", re.IGNORECASE)


def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data if isinstance(data, dict) else {}


def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)


def fetch_jobs(body):
    print(f"Fetching jobs from Snowflake careers API (size={body['size']})...")
    resp = requests.post(URL, json=body)
    resp.raise_for_status()
    return resp.json()


def ensure_all_results(body):
    """Fetch jobs, and if totalHits > hits, increase size and re-fetch."""
    data = fetch_jobs(body)
    refine = data.get("refineSearch", {})
    hits = refine.get("hits", 0)
    total_hits = refine.get("totalHits", 0)
    print(f"  hits={hits}, totalHits={total_hits}")
    if total_hits > hits:
        print(f"  Not all results returned. Increasing size to {total_hits + 10} and re-fetching...")
        body["size"] = total_hits + 10
        data = fetch_jobs(body)
        refine = data.get("refineSearch", {})
        hits = refine.get("hits", 0)
        total_hits = refine.get("totalHits", 0)
        print(f"  hits={hits}, totalHits={total_hits}")
    return data


def extract_job_id(apply_url):
    """Extract the job ID (last path segment) from the applyUrl."""
    return apply_url.rstrip("/").split("/")[-1]


def filter_jobs(jobs):
    """Filter jobs by title (software/engineer/developer) and Washington or U.S. remote location."""
    filtered = []
    for job in jobs:
        title = job.get("title", "")
        if not TITLE_PATTERN.search(title):
            continue
        multi_location = job.get("multi_location") or []
        if matches_location(job.get("location"), *multi_location):
            filtered.append(job)
    return filtered


def save_results_to_file(content, filepath):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)


def main():
    print("Loading visited job IDs...")
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())

    body = dict(BODY)
    data = ensure_all_results(body)

    jobs = data.get("refineSearch", {}).get("data", {}).get("jobs", [])
    print(f"Total jobs returned: {len(jobs)}")

    filtered = filter_jobs(jobs)
    print(f"Jobs matching title + location filters: {len(filtered)}")

    new_jobs = []
    for job in filtered:
        apply_url = job.get("applyUrl", "")
        job_id = extract_job_id(apply_url)
        if job_id and job_id not in visited_ids:
            new_jobs.append((job, job_id, apply_url))

    print(f"New (unvisited) jobs: {len(new_jobs)}")

    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        print("New jobs posted:")
        for job, job_id, apply_url in new_jobs:
            title = job.get("title", "Unknown Title")
            line = f"{title} : {apply_url}"
            print(line)
            output_lines.append(line)

    save_results_to_file("\n".join(output_lines), OUTPUT_FILE)

    # Update visited file with new job IDs
    now = datetime.now().isoformat()
    for _, job_id, _ in new_jobs:
        visited[job_id] = {"visited": now}
    save_visited(VISITED_FILE, visited)
    print(f"Visited jobs file updated ({len(new_jobs)} new entries added).")
    print("Done.")


if __name__ == "__main__":
    main()
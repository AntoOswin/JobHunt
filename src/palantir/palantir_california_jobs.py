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
BASE_URL = "https://www.palantir.com/api/lever/v1/postings?state=published"
RESPONSE_FILE = "palantir_california_jobs_response.json"
VISITED_FILE = "palantir_california_jobs_visited.json"
OUTPUT_FILE = "palantir_california_last_results.txt"
JOB_URL_TEMPLATE = "https://jobs.lever.co/palantir/{id}/apply"
TITLE_PATTERN = re.compile(r"software|developer|engineer", re.IGNORECASE)


def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=4)


def fetch_jobs(cursor=None):
    url = f"{BASE_URL}&offset={cursor}" if cursor else BASE_URL
    resp = requests.get(url, timeout=20)
    resp.raise_for_status()
    return resp.json()


def is_relevant_location(job):
    all_locations = job.get("categories", {}).get("allLocations", [])
    return matches_location(job.get("categories", {}).get("location"), *all_locations)


def filter_jobs(jobs):
    return [job for job in jobs if TITLE_PATTERN.search(job.get("text", "")) and is_relevant_location(job)]


def main():
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())

    jobs = {}
    cursor = None
    seen_cursors = set()
    while True:
        response = fetch_jobs(cursor)
        jobs.update((job["id"], job) for job in response["data"])
        if not response.get("hasNext"):
            break
        cursor = response["next"]
        if not cursor or cursor in seen_cursors:
            raise ValueError("Palantir returned an invalid pagination cursor")
        seen_cursors.add(cursor)
    filtered = filter_jobs(jobs.values())

    new_jobs = [job for job in filtered if job["id"] not in visited_ids]

    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        print(f"Found {len(new_jobs)} new job(s):")
        for job in new_jobs:
            job_id = job["id"]
            title = job["text"]
            link = JOB_URL_TEMPLATE.format(id=job_id)
            line = f"{title} : {link}"
            print(line)
            output_lines.append(line)
            visited[job_id] = {"visited": datetime.now().isoformat()}

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(output_lines))

    save_visited(VISITED_FILE, visited)


if __name__ == "__main__":
    main()

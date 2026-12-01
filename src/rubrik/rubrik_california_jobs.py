import json
import os
from datetime import datetime
from pathlib import Path
import sys

import requests

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from job_locations import matches_location

API_URL = "https://boards-api.greenhouse.io/v1/boards/rubrik/jobs"
RESPONSE_FILE = "rubrik_washington_jobs_response.json"
VISITED_FILE = "rubrik_california_jobs_visited.json"
OUTPUT_FILE = "rubrik_california_last_results.txt"


def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        if isinstance(data, dict):
            return data
        return {}


def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)


def fetch_jobs():
    response = requests.get(API_URL, params={"content": "true"}, timeout=25)
    response.raise_for_status()
    return response.json()


def filter_jobs(jobs):
    return [
        {
            "id": str(job["id"]),
            "title": job["title"],
            "url": job["absolute_url"],
            "location": job["location"]["name"],
        }
        for job in jobs
        if matches_location(job["location"]["name"])
        and any(department["name"] == "Engineering" for department in job.get("departments", []))
    ]


def main():
    print("Loading visited job IDs...")
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())

    # Fetch the careers page
    response = fetch_jobs()
    with open(RESPONSE_FILE, "w", encoding="utf-8") as f:
        json.dump(response, f, ensure_ascii=False)
    relevant_jobs = filter_jobs(response["jobs"])
    print(f"Total Washington or U.S. remote engineering jobs found: {len(relevant_jobs)}")

    # Deduplicate by job id
    seen = set()
    unique_jobs = []
    for job in relevant_jobs:
        if job["id"] and job["id"] not in seen:
            seen.add(job["id"])
            unique_jobs.append(job)
    print(f"Unique jobs after dedup: {len(unique_jobs)}")

    # Find new jobs not in visited
    new_jobs = [job for job in unique_jobs if job["id"] not in visited_ids]
    print(f"New jobs (not previously visited): {len(new_jobs)}")

    # Build output
    output_lines = []
    if not new_jobs:
        output_lines.append("No new jobs found.")
        print("No new jobs found.")
    else:
        for job in new_jobs:
            line = f"{job['title']} : {job['url']}"
            print(line)
            output_lines.append(line)

    # Write results
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(output_lines))
    print(f"Results written to {OUTPUT_FILE}")

    # Update visited with new jobs
    now = datetime.now().isoformat()
    for job in new_jobs:
        if job["id"]:
            visited[job["id"]] = {"visited": now}
    save_visited(VISITED_FILE, visited)
    print(f"Visited file updated with {len(new_jobs)} new job(s).")
    print("Done.")


if __name__ == "__main__":
    main()
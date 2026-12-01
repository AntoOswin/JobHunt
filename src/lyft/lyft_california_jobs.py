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
URL = "https://api.greenhouse.io/v1/boards/lyft/jobs?content=true"
RESPONSE_FILE = "lyft_california_jobs_response.json"
VISITED_FILE = "lyft_california_jobs_visited.json"
OUTPUT_FILE = "lyft_california_last_results.txt"
TITLE_PATTERN = re.compile(r"software|developer|engineer", re.IGNORECASE)


def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=4)


def fetch_jobs():
    resp = requests.get(URL)
    resp.raise_for_status()
    return resp.json()


def is_relevant_location(job):
    location_name = job.get("location", {}).get("name", "")
    return matches_location(location_name)

def filter_jobs(jobs):
    return [job for job in jobs if TITLE_PATTERN.search(job.get("title", "")) and is_relevant_location(job)]


def main():
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())

    response = fetch_jobs()
    jobs = response.get("jobs", [])
    filtered = filter_jobs(jobs)

    new_jobs = [job for job in filtered if str(job["id"]) not in visited_ids]

    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        print(f"Found {len(new_jobs)} new job(s):")
        for job in new_jobs:
            job_id = str(job["id"])
            title = job["title"]
            link = job["absolute_url"]
            line = f"{title} : {link}"
            print(line)
            output_lines.append(line)
            visited[job_id] = {"visited": datetime.now().isoformat()}

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(output_lines))

    save_visited(VISITED_FILE, visited)


if __name__ == "__main__":
    main()
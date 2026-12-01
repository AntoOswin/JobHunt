import json
import os
from datetime import datetime
from pathlib import Path
import sys

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from job_locations import matches_location

BASE_URL = "https://stripe.com/careers/search"
RESPONSE_FILE = "stripe_california_jobs_response.json"
VISITED_FILE = "stripe_california_jobs_visited.json"
OUTPUT_FILE = "stripe_california_last_results.txt"


def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=4)


def fetch_jobs():
    response = requests.get(BASE_URL, timeout=25)
    response.raise_for_status()
    page_data = BeautifulSoup(response.text, "html.parser").find(id="__NEXT_DATA__")
    if not page_data:
        raise ValueError("Stripe job index was missing")
    return json.loads(page_data.string)["props"]["pageProps"]["jobIndexData"]


def main():
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())
    data = fetch_jobs()
    with open(RESPONSE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=4)

    all_jobs = []
    locations = data["filters"]["locations"]
    for job in data["listings"]:
        names = []
        for index in job["locationIndices"]:
            location = locations[index]
            if location.get("countryCode") in (None, "US"):
                names.append(location["name"])
        if "software" in job["title"].lower() and matches_location(*names):
            job_id = str(job["greenhouseId"])
            url = f"https://stripe.com/careers/listing/{job['slug']}/{job_id}"
            all_jobs.append({"id": job_id, "title": job["title"], "url": url})

    # Deduplicate by job id (same job can appear for multiple locations)
    seen = set()
    unique_jobs = []
    for job in all_jobs:
        if job["id"] not in seen:
            seen.add(job["id"])
            unique_jobs.append(job)

    new_jobs = [job for job in unique_jobs if job["id"] not in visited_ids]

    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        print(f"Found {len(new_jobs)} new job(s):")
        for job in new_jobs:
            line = f"{job['title']} : {job['url']}"
            print(line)
            output_lines.append(line)
            visited[job["id"]] = {"visited": datetime.now().isoformat()}

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(output_lines))

    save_visited(VISITED_FILE, visited)


if __name__ == "__main__":
    main()

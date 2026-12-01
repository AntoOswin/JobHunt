import requests
import json
import os
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from job_locations import workday_location_ids

# Constants
URL = "https://intel.wd1.myworkdayjobs.com/wday/cxs/intel/External/jobs"
HEADERS = {
    "Content-Type": "application/json"
}
RESPONSE_FILE = "intel_folsom_jobs_response.json"
VISITED_FILE = "intel_folsom_jobs_visited.json"
OUTPUT_FILE = "intel_folsom_last_results.txt"

PAGE_LIMIT = 20

# Load previous job IDs
def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data if isinstance(data, dict) else {}

# Save visited job IDs
def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)

# Fetch jobs from API
def fetch_jobs(offset, location_ids=None):
    payload = {
        "appliedFacets": {"locations": location_ids} if location_ids else {},
        "limit": PAGE_LIMIT,
        "offset": offset,
        "searchText": ""
    }
    response = requests.post(URL, headers=HEADERS, json=payload, timeout=20)
    response.raise_for_status()
    return response.json()

# Extract job IDs
def extract_job_ids(job_postings):
    return {job["bulletFields"][-1] for job in job_postings if "bulletFields" in job and job["bulletFields"]}

# Save results to file
def save_results_to_file(content, filepath):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

def main():
    # Load previous job IDs
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())
    all_job_postings = []
    offset = 0
    location_ids = workday_location_ids(fetch_jobs(0))
    while location_ids:
        # Fetch jobs with current offset
        response = fetch_jobs(offset, location_ids)
        job_postings = response.get("jobPostings", [])
        if not job_postings:
            break
        all_job_postings.extend(job_postings)
        # If the number of jobs fetched is less than the page limit, we must be on the last page
        if len(job_postings) < PAGE_LIMIT:
            break
        offset += PAGE_LIMIT

    # Extract current job IDs
    current_job_ids = extract_job_ids(all_job_postings)
    # Determine new jobs
    new_job_ids = current_job_ids - visited_ids
    # Only include jobs with required fields
    new_jobs = [job for job in all_job_postings if job.get("bulletFields") and job["bulletFields"][-1] in new_job_ids and job.get("externalPath")]

    # Prepare output lines
    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        print("New jobs posted:")
        for job in new_jobs:
            try:
                job_link = f"https://intel.wd1.myworkdayjobs.com/en-US/External{job['externalPath']}"
                line = f"{job['title']} : {job_link}"
                print(line)
                output_lines.append(line)
            except Exception as e:
                print(f"Skipping job due to error: {e}")
                continue

    save_results_to_file("\n".join(output_lines), OUTPUT_FILE)

    # Save the latest response
    with open(RESPONSE_FILE, "w", encoding="utf-8") as f:
        json.dump({"jobPostings": all_job_postings}, f, indent=4, ensure_ascii=False)
    # Update visited with new job IDs
    now = datetime.now().isoformat()
    for job_id in current_job_ids:
        if job_id not in visited:
            visited[job_id] = {"visited": now}
    save_visited(VISITED_FILE, visited)

if __name__ == "__main__":
    main()
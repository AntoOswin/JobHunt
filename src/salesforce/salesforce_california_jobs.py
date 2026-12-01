import requests
import json
import os
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from job_locations import workday_location_ids

# Constants
API_URL = "https://salesforce.wd12.myworkdayjobs.com/wday/cxs/salesforce/External_Career_Site/jobs"
HEADERS = {"Content-Type": "application/json"}
POST_BODY = {"appliedFacets":{"jobFamilyGroup":["14fa3452ec7c1011f90d0002a2100000"]},"limit":20,"offset":0,"searchText":""}
RESPONSE_FILE = "salesforce_california_jobs_response.json"
VISITED_FILE = "salesforce_california_jobs_visited.json"
OUTPUT_FILE = "salesforce_california_jobs_last_results.txt"
PAGE_LIMIT = 20

# Load previous job IDs
def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data if isinstance(data, dict) else {}

# Fetch jobs from API
def fetch_jobs(offset, location_ids=None):
    post_body = POST_BODY.copy()
    post_body["offset"] = offset
    if location_ids:
        post_body["appliedFacets"] = {**POST_BODY["appliedFacets"], "locations": location_ids}
    response = requests.post(API_URL, headers=HEADERS, json=post_body, timeout=20)
    response.raise_for_status()
    return response.json()


# Extract job IDs
def extract_job_ids(job_postings):
    return {job["bulletFields"][0] for job in job_postings if "bulletFields" in job and job["bulletFields"]}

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
    page = 1
    location_ids = workday_location_ids(fetch_jobs(0))
    while location_ids:
        # Fetch jobs with pagination
        print(f"Loading page {page} (offset {offset})...")
        response = fetch_jobs(offset, location_ids)
        job_postings = response.get("jobPostings", [])
        if not job_postings:
            break
        all_job_postings.extend(job_postings)
        if len(job_postings) < PAGE_LIMIT:
            break
        offset += PAGE_LIMIT
        page += 1

    # Extract current job IDs
    current_job_ids = extract_job_ids(all_job_postings)

    # Find new jobs, only include jobs with required fields
    new_job_ids = current_job_ids - visited_ids
    new_jobs = [job for job in all_job_postings if job.get("bulletFields") and job["bulletFields"][0] in new_job_ids and job.get("externalPath")]

    # Prepare output lines
    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        print("New jobs posted:")
        for job in new_jobs:
            try:
                job_link = f"https://salesforce.wd12.myworkdayjobs.com/en-US/External_Career_Site{job['externalPath']}"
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
    with open(VISITED_FILE, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)

if __name__ == "__main__":
    main()

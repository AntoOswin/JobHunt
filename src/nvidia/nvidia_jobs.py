import requests
import json
import os
from datetime import datetime

# Constants
API_URL = "https://nvidia.wd5.myworkdayjobs.com/wday/cxs/nvidia/NVIDIAExternalCareerSite/jobs"
HEADERS = {"Content-Type": "application/json"}
RESPONSE_FILE = "nvidia_jobs_response.json"
VISITED_FILE = "nvidia_jobs_visited.json"
OUTPUT_FILE = "nvidia_jobs_last_results.txt"
PAGE_LIMIT = 20
POST_BODY = {"appliedFacets":{"locationHierarchy1":["2fcb99c455831013ea52fb338f2932d8"],"locationHierarchy2":["0c3f5f117e9a0101f63dc469c3010000"]},"limit":PAGE_LIMIT,"offset":0,"searchText":"software"}

# Load previous job IDs
def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data if isinstance(data, dict) else {}

# Fetch jobs from API
def fetch_jobs(offset):
    post_body = POST_BODY.copy()
    post_body["offset"] = offset
    response = requests.post(API_URL, headers=HEADERS, json=post_body)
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
    while True:
        # Fetch jobs with pagination
        response = fetch_jobs(offset)
        job_postings = response.get("jobPostings", [])
        if not job_postings:
            break
        all_job_postings.extend(job_postings)
        if len(job_postings) < PAGE_LIMIT:
            break
        offset += PAGE_LIMIT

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
                job_link = f"https://nvidia.wd5.myworkdayjobs.com/en-US/NVIDIAExternalCareerSite{job['externalPath']}"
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

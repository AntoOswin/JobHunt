import curl_cffi.requests
import json
import os
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from job_locations import workday_location_ids

# Constants
SITE_URL = "https://crowdstrike.wd5.myworkdayjobs.com/crowdstrikecareers"
API_URL = "https://crowdstrike.wd5.myworkdayjobs.com/wday/cxs/crowdstrike/crowdstrikecareers/jobs"
RESPONSE_FILE = "crowdstrike_jobs_response.json"
VISITED_FILE = "crowdstrike_jobs_visited.json"
OUTPUT_FILE = "crowdstrike_jobs_last_results.txt"
PAGE_LIMIT = 20

# Load previous job IDs
def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data if isinstance(data, dict) else {}

POST_BODY = {
    "appliedFacets": {"locationCountry": ["bc33aa3152ec42d4995f4791a106ed09"]},
    "limit": PAGE_LIMIT,
    "offset": 0,
    "searchText": "software",
}

# Create a session that mimics a browser and obtains Workday session cookies
def create_session():
    session = curl_cffi.requests.Session(impersonate="chrome")
    session.get(SITE_URL, timeout=30)
    csrf_token = session.cookies.get("CALYPSO_CSRF_TOKEN", "")
    session.headers.update({
        "Content-Type": "application/json",
        "Accept": "application/json",
        "Referer": SITE_URL,
        "Origin": "https://crowdstrike.wd5.myworkdayjobs.com",
        "x-calypso-csrf-token": csrf_token,
    })
    return session

# Fetch jobs from API
def fetch_jobs(session, offset, location_ids=None):
    post_body = POST_BODY.copy()
    post_body["offset"] = offset
    if location_ids:
        post_body["appliedFacets"] = {**POST_BODY["appliedFacets"], "locations": location_ids}
    response = session.post(API_URL, json=post_body, timeout=30)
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
    existing_ids = set()
    offset = 0
    page = 1
    total_pages = None
    session = create_session()
    location_ids = workday_location_ids(fetch_jobs(session, 0))
    while location_ids:
        # Fetch jobs with pagination
        response = fetch_jobs(session, offset, location_ids)
        if total_pages is None:
            total = response.get("total", 0)
            total_pages = (total + PAGE_LIMIT - 1) // PAGE_LIMIT if total else "?"
        print(f"Fetching page {page} of {total_pages}...")
        job_postings = response.get("jobPostings", [])
        if not job_postings:
            break
        added = 0
        for job in job_postings:
            bf = job.get("bulletFields")
            if not bf:
                continue
            job_id = bf[0]
            if job_id not in existing_ids:
                all_job_postings.append(job)
                existing_ids.add(job_id)
                added += 1
        if added == 0 or len(job_postings) < PAGE_LIMIT:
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
                job_link = f"https://crowdstrike.wd5.myworkdayjobs.com/en-US/crowdstrikecareers{job['externalPath']}"
                line = f"{job['title']} : {job_link}"
                print(line)
                output_lines.append(line)
            except Exception as e:
                print(f"Skipping job due to error: {e}")
                continue

    # Save results to file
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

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

POST_BODY = {"appliedFacets":{"locationCountry":["bc33aa3152ec42d4995f4791a106ed09"],"locations":["27086a67c2690181d24a9c327201c120","27086a67c269011fea5f82cc3a014503","485d2ed4bd500186161233b1b119379a","27086a67c26901ebfbf218103b019403","27086a67c26901a2a6359a283b01ac03","70662d6f86df018759ec1675a6013785","c030e4ea75f701d222f1e9b76101a521","27086a67c269016d3a076e743b012e04","27086a67c269012a28b5d4bc3b01fa04","27086a67c2690157e33201a63b01b604","27086a67c269010c191662cd3b012405","27086a67c269019e099012f63b016505","27086a67c269010bdbf2bbe03b014505","7993838c672601b3b8e181a4b601cfaa","27086a67c26901dba3d088d43801cf00","27086a67c269011339e93ab23801b600","27086a67c26901cfb3352ac13801c600","27086a67c26901f165bc026c38012fff","27086a67c26901bbe3a25d5c3a019e02","67c013d7bbd2011e572d37482011fd84","27086a67c2690138b3caf9753901a501","27086a67c26901297a233c863901aa01","27086a67c269015c63e42e6639019b01","27086a67c2690111022c374c39017e01","27086a67c26901871d68b0ed3801f900","27086a67c2690175b5b1480539012a01","27086a67c269015a95617a257301c421","27086a67c2690186ed3ca9a83901c401","485d2ed4bd5001e8550894cfb019c498","27086a67c26901b1fafd27153a014502","485d2ed4bd5001ffae69e199b119fa99","27086a67c26901523df6fdcc3901eb01","27086a67c26901094249aeb33a010a03","f7e78ef5bc2e01254ec03f03af0eeb4f","27086a67c2690134cbc051453801c9fe","27086a67c269017fecb2fc9b38016d00","67c013d7bbd201b726587e342011f884","27086a67c269017f7f6167d137014cfe","27086a67c26901700429f2be370120fe","27086a67c2690197c12a2f133801a0fe","27086a67c269010ba62cb41e37017afd","27086a67c269015792c0aa0e370120fd","27086a67c26901eec54d58fc360119fd","27086a67c269015fa65dcccd32018bf8","27086a67c26901a473b14a3c3401bff9","27086a67c269011eb4d8d97e2701b3eb","20feac86ebdd0102586dc95b42138d6f"]},
    "limit": PAGE_LIMIT,
    "offset": 0,
    "searchText": "software"}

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

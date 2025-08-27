import requests
import json
import os

# Constants
URL = "https://intel.wd1.myworkdayjobs.com/wday/cxs/intel/External/jobs"
PAYLOAD = {
    "appliedFacets": {
        "locations": ["1e4a4eb3adf1018c4bf78f77bf8112d0"]
    },
    "searchText": ""
}
HEADERS = {
    "Content-Type": "application/json"
}
RESPONSE_FILE = "IntelFolsomResponse.json"

def load_previous_jobs(filepath):
    if not os.path.exists(filepath):
        return set()
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return {job["bulletFields"][0] for job in data.get("jobPostings", [])}

def fetch_current_jobs():
    response = requests.post(URL, headers=HEADERS, json=PAYLOAD)
    response.raise_for_status()
    return response.json()

def extract_job_ids(job_postings):
    return {job["bulletFields"][0] for job in job_postings}

def alert_new_jobs(new_jobs):
    if not new_jobs:
        print("No new jobs found.")
        return
    print("New jobs posted:")
    for job in new_jobs:
        print(f"- {job['title']} ({job['bulletFields'][0]})")

def main():
    # Load previous job IDs
    previous_job_ids = load_previous_jobs(RESPONSE_FILE)

    # Fetch current jobs
    current_response = fetch_current_jobs()
    current_job_postings = current_response.get("jobPostings", [])
    current_job_ids = extract_job_ids(current_job_postings)

    # Find new jobs
    new_job_ids = current_job_ids - previous_job_ids
    new_jobs = [job for job in current_job_postings if job["bulletFields"][0] in new_job_ids]

    # Alert if there are new jobs
    alert_new_jobs(new_jobs)

    # Save the latest response
    with open(RESPONSE_FILE, "w", encoding="utf-8") as f:
        json.dump(current_response, f, indent=4, ensure_ascii=False)

if __name__ == "__main__":
    main()
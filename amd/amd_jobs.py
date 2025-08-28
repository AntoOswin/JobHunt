import requests
import json
import os
import re

# Constants
BASE_URL = "https://careers.amd.com/api/jobs?country=United%20States&page=1&sortBy=posted_date&city=Folsom&descending=true&limit=100&internal=false"
VISITED_FILE = "./amd_jobs_visited.json"
RESULTS_FILE = "./amd_last_results.txt"
PAGE_LIMIT = 100
JOB_URL = "https://careers.amd.com/careers-home/jobs/{job_id}?lang=en-us"

def load_previous_jobs(filepath):
    if not os.path.exists(filepath):
        return set()
    with open(filepath, "r", encoding="utf-8") as f:
        return set(json.load(f))

def save_visited(filepath, job_ids):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(list(job_ids), f, indent=2)

def fetch_jobs(page):
    url = re.sub(r"page=\d+", f"page={page}", BASE_URL)
    response = requests.get(url)
    response.raise_for_status()
    return response.json()

def extract_job_ids(jobs):
    return {job["data"]["req_id"] for job in jobs if "data" in job and job["data"].get("req_id")}

def main():
    previous_job_ids = load_previous_jobs(VISITED_FILE)
    all_jobs = []
    page = 1
    while True:
        response = fetch_jobs(page)
        jobs = response.get("jobs", [])
        if not jobs:
            break
        all_jobs.extend(jobs)
        if len(jobs) < PAGE_LIMIT:
            break
        page += 1

    current_job_ids = extract_job_ids(all_jobs)
    new_job_ids = current_job_ids - previous_job_ids
    new_jobs = [job for job in all_jobs if job["data"].get("req_id") in new_job_ids]

    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        print("New jobs posted:")
        for job in new_jobs:
            try:
                job_id = job["data"]["req_id"]
                job_title = job["data"].get("title", "")
                job_link = JOB_URL.format(job_id=job_id)
                line = f"{job_title} : {job_link}"
                print(line)
                output_lines.append(line)
            except Exception as e:
                print(f"Skipping job due to error: {e}")
                continue
        with open(RESULTS_FILE, "w", encoding="utf-8") as f:
            f.write("\n".join(output_lines))

    save_visited(VISITED_FILE, current_job_ids)

if __name__ == "__main__":
    main()

import requests
import json
import os
import re
from datetime import datetime

# Constants
BASE_URL = "https://wtcfns.hubspot.com/careers/graphql"
VISITED_FILE = "./hubspot_jobs_visited.json"
RESULTS_FILE = "./hubspot_last_results.txt"
PAYLOAD = {"operationName": "Jobs", "variables": {"departmentIds": [],
                                                  "officeIds": [6133, 43769, 57033, 61530, 43765, 43767, 43770, 43768,
                                                                43766, 80765, 80764, 85797, 85799, 85798, 88301, 88305,
                                                                68875], "languages": ["English"],
                                                  "roleTypes": ["Individual Contributor"]},
           "query": "query Jobs($departmentIds: [Int], $officeIds: [Int], $languages: [String], $roleTypes: [String], $searchQuery: String) {\n  jobs(departmentIds: $departmentIds, officeIds: $officeIds, languages: $languages, roleTypes: $roleTypes, searchQuery: $searchQuery) {\n    id\n    title\n    department {\n      name\n      id\n      __typename\n    }\n    office {\n      id\n      location\n      __typename\n    }\n    location {\n      name\n      __typename\n    }\n    __typename\n  }\n}\n"}
JOB_URL = "https://www.hubspot.com/careers/jobs/{job_id}"

def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data if isinstance(data, dict) else {}

def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)

def fetch_jobs():
    resp = requests.post(BASE_URL, json=PAYLOAD)
    resp.raise_for_status()
    return resp.json()

def extract_job_ids(jobs):
    return {str(job["id"]) for job in jobs if "id" in job}

def save_results_to_file(content, filepath):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

def main():
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())
    response = fetch_jobs()
    jobs = response.get("data", {}).get("jobs", [])
    # Filter jobs by title and location
    filtered = []
    for job in jobs:
        title = job.get("title", "")
        location = job.get("location", {}).get("name", "")
        if re.search(r"software|engineer|developer", title, re.IGNORECASE) and re.search(r"usa", location, re.IGNORECASE):
            filtered.append(job)
    current_job_ids = extract_job_ids(filtered)
    new_job_ids = current_job_ids - visited_ids
    new_jobs = [job for job in filtered if str(job["id"]) in new_job_ids]
    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        print("New jobs posted:")
        for job in new_jobs:
            try:
                job_id = job["id"]
                title = job["title"]
                link = JOB_URL.format(job_id=job_id)
                line = f"{title} : {link}"
                print(line)
                output_lines.append(line)
            except Exception as e:
                print(f"Skipping job due to error: {e}")
                continue
    save_results_to_file("\n".join(output_lines), RESULTS_FILE)
    now = datetime.now().isoformat()
    for job_id in current_job_ids:
        if job_id not in visited:
            visited[job_id] = {"visited": now}
    save_visited(VISITED_FILE, visited)

if __name__ == "__main__":
    main()



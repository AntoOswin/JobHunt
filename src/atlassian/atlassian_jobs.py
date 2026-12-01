import requests
import json
import os
import re
from datetime import datetime
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from job_locations import is_us_remote, is_washington

# Constants
BASE_URL = "https://www.atlassian.com/endpoint/careers/listings"
VISITED_FILE = "./atlassian_jobs_visited.json"
RESULTS_FILE = "./atlassian_last_results.txt"
RESPONSE_FILE = "atlassian_jobs_response.json"

# Load previous job IDs
def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data if isinstance(data, dict) else {}

# Fetch jobs from API (no pagination needed)
def fetch_jobs():
    response = requests.get(BASE_URL)
    response.raise_for_status()
    return response.json()

# Extract job IDs
def extract_job_ids(job_postings):
    return {str(job["id"]) for job in job_postings if "id" in job}

# Save results to file
def save_results_to_file(content, filepath):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

def is_relevant_location(locations):
    locations = [location.strip().lower() for location in locations]
    if any(is_washington(location) or "united states or remote" in location for location in locations):
        return True

    # Atlassian uses this placeholder alongside local postings in multiple countries.
    unspecified_remote = "remote - remote"
    if any(is_us_remote(location) for location in locations if location != unspecified_remote):
        return True
    return unspecified_remote in locations and any("united states" in location for location in locations)


def filter_and_sort_jobs(jobs):
    filtered = [job for job in jobs if is_relevant_location(job.get("locations") or [])]
    # 2. Only keep jobs with 'software engineer' in overview OR title (case-insensitive)
    filtered2 = []
    for job in filtered:
        responsibilities = job.get("responsibilities", "")
        qualifications = job.get("qualifications", "")
        title = job.get("title", "")
        if re.search(r"engineer", responsibilities, re.IGNORECASE) or re.search(r"engineer", qualifications, re.IGNORECASE) or re.search(r"engineer", title, re.IGNORECASE):
            filtered2.append(job)
    #     else:
    #         print(f"Filtered out (overview/title): {job.get('id')} {job.get('title')}")
    # print(f"Jobs after overview/title filter: {len(filtered2)}")
    # 3. Sort by portalJobPost.updatedDate descending
    def parse_date(job):
        date_str = job.get("portalJobPost", {}).get("updatedDate", "")
        try:
            return datetime.strptime(date_str, "%Y-%m-%d %I:%M %p")
        except Exception:
            # print(f"Date parse failed for job {job.get('id')}: {date_str}")
            return datetime.min
    filtered2.sort(key=parse_date, reverse=True)
    # print(f"Jobs after sorting: {len(filtered2)}")
    return filtered2

def extract_job_info(job):
    return {
        "id": job.get("id"),
        "title": job.get("title"),
        "link": job.get("portalJobPost", {}).get("portalUrl")
    }

def main():
    # Load previous job IDs
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())
    # Always fetch jobs from API
    jobs = fetch_jobs()
    # Save the latest response for logging/debugging
    with open(RESPONSE_FILE, "w", encoding="utf-8") as f:
        json.dump(jobs, f, indent=4, ensure_ascii=False)
    filtered_jobs = filter_and_sort_jobs(jobs)
    current_job_ids = extract_job_ids(filtered_jobs)
    new_job_ids = current_job_ids - visited_ids
    # print(f"Previous job IDs: {len(visited_ids)}")
    # print(f"Current job IDs after filter: {len(current_job_ids)}")
    # print(f"New job IDs: {len(new_job_ids)}")
    new_jobs = [job for job in filtered_jobs if str(job.get("id")) in new_job_ids]
    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        print("New jobs posted:")
        for job in new_jobs:
            try:
                job_info = extract_job_info(job)
                line = f"{job_info['title']} : {job_info['link']}"
                print(line)
                output_lines.append(line)
            except Exception as e:
                print(f"Skipping job due to error: {e}")
                continue

    save_results_to_file("\n".join(output_lines), RESULTS_FILE)
    # Update visited with new job IDs
    now = datetime.now().isoformat()
    for job_id in current_job_ids:
        if str(job_id) not in visited:
            visited[str(job_id)] = {"visited": now}
    with open(VISITED_FILE, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)

if __name__ == "__main__":
    main()



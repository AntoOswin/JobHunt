import requests
import json
import os
import re
from datetime import datetime

# Constants
URL = "https://www.databricks.com/careers-assets/page-data/company/careers/open-positions/page-data.json?department=Engineering&location=California"
RESPONSE_FILE = "databricks_california_jobs_response.json"
VISITED_FILE = "databricks_california_jobs_visited.json"
OUTPUT_FILE = "databricks_california_last_results.txt"


def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        if isinstance(data, dict):
            return data
        return {}


def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)


def fetch_jobs_data():
    print("Fetching Databricks California Engineering jobs...")
    resp = requests.get(URL)
    resp.raise_for_status()
    return resp.json()


def is_california_job(job):
    """Check if the job has California mentioned in offices or location."""
    offices = job.get("offices", [])
    for office in offices:
        name = office.get("name", "")
        if "california" in name.lower():
            return True
    location = job.get("location", {})
    if location and "california" in location.get("name", "").lower():
        return True
    return False


def is_software_engineering_job(job):
    """Check if the job title contains software engineer(ing) related keywords."""
    title = job.get("title", "").lower()
    return bool(re.search(r"software|engineer", title))


def extract_jobs_from_response(data):
    """Extract all job objects from the response data, handling both
    allGreenhouseDepartment.nodes and department-level jobs arrays."""
    jobs = []
    page_context = data.get("result", {}).get("pageContext", {}).get("data", {})

    # Handle allGreenhouseDepartment which may have nodes or jobs
    greenhouse_dept = page_context.get("allGreenhouseDepartment", {})
    if isinstance(greenhouse_dept, dict):
        nodes = greenhouse_dept.get("nodes", [])
        jobs.extend(nodes)
        dept_jobs = greenhouse_dept.get("jobs", [])
        jobs.extend(dept_jobs)
    elif isinstance(greenhouse_dept, list):
        for item in greenhouse_dept:
            nodes = item.get("nodes", [])
            jobs.extend(nodes)
            dept_jobs = item.get("jobs", [])
            jobs.extend(dept_jobs)

    # Handle allGreenhouseJob which may have nodes or jobs
    greenhouse_job = page_context.get("allGreenhouseJob", {})
    if isinstance(greenhouse_job, dict):
        nodes = greenhouse_job.get("nodes", [])
        jobs.extend(nodes)
        dept_jobs = greenhouse_job.get("jobs", [])
        jobs.extend(dept_jobs)
    elif isinstance(greenhouse_job, list):
        for item in greenhouse_job:
            nodes = item.get("nodes", [])
            jobs.extend(nodes)
            dept_jobs = item.get("jobs", [])
            jobs.extend(dept_jobs)

    # Also iterate over any other top-level entries in pageContext.data
    # that are lists of department objects with jobs arrays
    for key, value in page_context.items():
        if key in ("allGreenhouseDepartment", "allGreenhouseJob"):
            continue
        if isinstance(value, list):
            for item in value:
                if isinstance(item, dict) and "jobs" in item:
                    jobs.extend(item["jobs"])
        elif isinstance(value, dict) and "jobs" in value:
            jobs.extend(value["jobs"])

    return jobs


def main():
    print("Loading visited job IDs...")
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())

    data = fetch_jobs_data()

    # Save response for debugging
    with open(RESPONSE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"Response saved to {RESPONSE_FILE}")

    all_jobs = extract_jobs_from_response(data)
    print(f"Total jobs extracted from response: {len(all_jobs)}")

    # Filter: California + Software Engineering
    filtered_jobs = []
    for job in all_jobs:
        if is_california_job(job) and is_software_engineering_job(job):
            filtered_jobs.append(job)
    print(f"Jobs matching California + Software Engineering: {len(filtered_jobs)}")

    # Deduplicate by internal_job_id
    seen = set()
    unique_jobs = []
    for job in filtered_jobs:
        job_id = str(job.get("internal_job_id", ""))
        if job_id and job_id not in seen:
            seen.add(job_id)
            unique_jobs.append(job)
    print(f"Unique jobs after dedup: {len(unique_jobs)}")

    # Find new jobs not in visited
    new_jobs = [
        job for job in unique_jobs
        if str(job.get("internal_job_id", "")) not in visited_ids
    ]
    print(f"New jobs (not previously visited): {len(new_jobs)}")

    # Build output
    output_lines = []
    if not new_jobs:
        output_lines.append("No new jobs found.")
        print("No new jobs found.")
    else:
        for job in new_jobs:
            title = job.get("title", "Unknown Title").strip()
            url = job.get("absolute_url", "").strip()
            line = f"{title} : {url}"
            print(line)
            output_lines.append(line)

    # Write results
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(output_lines))
    print(f"Results written to {OUTPUT_FILE}")

    # Update visited with new jobs
    now = datetime.now().isoformat()
    for job in new_jobs:
        job_id = str(job.get("internal_job_id", ""))
        if job_id:
            visited[job_id] = {"visited": now}
    save_visited(VISITED_FILE, visited)
    print(f"Visited file updated with {len(new_jobs)} new job(s).")
    print("Done.")


if __name__ == "__main__":
    main()
import requests
import json
import re
from pathlib import Path
import sys
import os
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from job_locations import is_us_remote, matches_location

# Constants
SITE_URL = "https://www.metacareers.com"
BASE_URL = f"{SITE_URL}/api/graphql/"
JOB_SEARCH_URL = f"{SITE_URL}/jobsearch/"
JOB_URL = f"{SITE_URL}/profile/job_details/{{job_id}}"
SEARCH_OFFICES = ["Seattle, WA", "Bellevue, WA", "Redmond, WA", "Remote, US"]
SEARCH_ROLE = "Full time employment"
QUERY_NAME = "CareersJobSearchResultsDataQuery"
QUERY_ID = "40084319704492118"
VISITED_FILE = "./facebook_jobs_visited.json"
RESULTS_FILE = "./facebook_last_results.txt"


# Util: Load visited job IDs
def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data if isinstance(data, dict) else {}

# Util: Save visited job IDs
def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)

# Util: Fetch jobs from API
def fetch_jobs():
    referer_params = {"q": "software", "roles[0]": SEARCH_ROLE, "sort_by_new": "true"}
    referer_params.update({f"offices[{i}]": office for i, office in enumerate(SEARCH_OFFICES)})
    with requests.Session() as session:
        page = session.get(JOB_SEARCH_URL, params=referer_params, timeout=20)
        page.raise_for_status()
        token = re.search(r'"LSD",\[\],\{"token":"([^"]+)"', page.text)
        if not token:
            raise ValueError("Meta public job search did not provide a request token")
        token = token.group(1)
        variables = {
            "isLoggedIn": False,
            "viewasUserID": None,
            "search_input": {
                "q": "software",
                "offices": SEARCH_OFFICES,
                "roles": [SEARCH_ROLE],
                "sort_by_new": True,
                "results_per_page": None,
                "is_remote_only": False,
            },
        }
        response = session.post(
            BASE_URL,
            data={
                "__a": "1", "__user": "0", "av": "0", "lsd": token,
                "fb_api_caller_class": "RelayModern", "fb_api_req_friendly_name": QUERY_NAME,
                "variables": json.dumps(variables), "doc_id": QUERY_ID, "server_timestamps": "true",
            },
            headers={"X-FB-LSD": token, "Origin": SITE_URL, "Referer": page.url, "X-FB-Friendly-Name": QUERY_NAME},
            timeout=20,
        )
        response.raise_for_status()
        return response.json()


def extract_jobs(response):
    results = response["data"]["job_search_with_featured_jobs_v2"]
    return [
        job for job in results["all_jobs"]
        if matches_location(*(job.get("locations") or []))
    ]


# Util: Classify jobs
def classify_jobs(jobs):
    print(f"Classifying {len(jobs)} new jobs...")
    remote = []
    in_person_washington = []
    non_sde = []
    
    for job in jobs:
        title = job.get("title", "")
        locations = job.get("locations", [])
        
        # Check if it's a manager role or doesn't have both 'software' and 'engineer'
        title_lower = title.lower()
        is_leadership = "manager" in title_lower or "leadership" in title_lower
        has_software_and_engineer = "software" in title_lower and "engineer" in title_lower
        
        if is_leadership or not has_software_and_engineer:
            non_sde.append(job)
        elif any(is_us_remote(location) for location in locations):
            remote.append(job)
        else:
            in_person_washington.append(job)
    
    print("Classification complete.")
    return remote, in_person_washington, non_sde

# Util: Save results to file
def save_results_to_file(content, filepath):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

# Main logic
def main():
    print("Loading visited job IDs...")
    visited = load_visited(VISITED_FILE)
    
    # Fetch jobs from API
    response = fetch_jobs()
    jobs = extract_jobs(response)
    
    
    print(f"Fetched {len(jobs)} jobs from API.")
    
    # Filter out already visited jobs
    visited_ids = set(visited.keys())
    new_jobs = [job for job in jobs if job.get("id") not in visited_ids]
    
    print(f"Found {len(new_jobs)} new jobs.")
    
    # Print and classify new jobs
    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        remote, in_person, non_sde = classify_jobs(new_jobs)
        
        def print_jobs(title, found_jobs):
            if not found_jobs:
                return
            print(f"\n{title}:")
            output_lines.append(f"{title}:")
            for job in found_jobs:
                job_url = JOB_URL.format(job_id=job['id'])
                line = f"{job['title']} : {job_url}"
                print(line)
                output_lines.append(line)
        
        # Print in order: Remote, Washington onsite or hybrid, Non SDE
        print_jobs("Remote", remote)
        print_jobs("Washington onsite or hybrid", in_person)
        # Commenting out Non SDE jobs to reduce noise
        # print_jobs("Potential Non SDE", non_sde)

    # Save results to file
    save_results_to_file("\n".join(output_lines), RESULTS_FILE)

    # Update visited file
    print(f"Updating visited jobs file with {len(new_jobs)} new job(s)...")
    now = datetime.now().isoformat()
    for job in new_jobs:
        jid = job["id"]
        if jid not in visited:
            visited[jid] = {"visited": now}
    save_visited(VISITED_FILE, visited)
    print("Visited jobs file updated.")
    print("Done.")

if __name__ == "__main__":
    main()

import requests
import json
import os
import re
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor

# Constants
BASE_URL = "https://eeho.fa.us2.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitions?onlyData=true&expand=requisitionList.workLocation,requisitionList.otherWorkLocations,requisitionList.secondaryLocations,flexFieldsFacet.values,requisitionList.requisitionFlexFields&finder=findReqs;siteNumber=CX_45001,facetsList=LOCATIONS%3BWORK_LOCATIONS%3BWORKPLACE_TYPES%3BTITLES%3BCATEGORIES%3BORGANIZATIONS%3BPOSTING_DATES%3BFLEX_FIELDS,limit=14,keyword=%22software%20engineer%22,locationId=300000000149325,sortBy=POSTING_DATES_DESC"
DETAILS_URL = "https://eeho.fa.us2.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitionDetails?expand=all&onlyData=true&finder=ById;Id=\"{job_id}\""
VISITED_FILE = "./oracle_jobs_visited.json"
RESULTS_FILE = "./oracle_last_results.txt"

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
def fetch_jobs(offset, recent_only=False):
    print(f"Fetching jobs from API with offset {offset}...")
    recent = ",selectedPostingDatesFacet=7" if recent_only else ""
    url = f"{BASE_URL}{recent},offset={offset}"
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    return resp.json()

# Util: Extract jobs from API response
def extract_jobs(response):
    items = response.get("items", [])
    if not items:
        return []
    return items[0].get("requisitionList", [])

# Util: Fetch job details for ExternalDescriptionStr
def fetch_job_details(job_id):
    print(f"Fetching job details for job ID {job_id}...")
    url = DETAILS_URL.format(job_id=job_id)
    resp = requests.get(url, timeout=15)
    resp.raise_for_status()
    data = resp.json()
    items = data.get("items", [])
    if not items:
        return ""
    return items[0].get("ExternalDescriptionStr", "") or ""

# Util: Case and space insensitive search
def insensitive_search(pattern, text):
    pattern = pattern.replace(" ", "\\s*")  # allow for any whitespace
    return re.search(pattern, text, re.IGNORECASE)

# Util: Classify jobs (with details API)
def classify_jobs(jobs):
    print(f"Classifying {len(jobs)} new jobs (fetching details for each)...")
    engineering = []
    non_sde = []
    for job in jobs:
        title = job["Title"].lower()
        if any(keyword in title for keyword in ("software", "engineer", "developer")):
            engineering.append(job)
        else:
            non_sde.append(job)
    potential_matches = []
    inperson_hybrid = []
    with ThreadPoolExecutor(max_workers=5) as executor:
        descriptions = executor.map(fetch_job_details, (job["Id"] for job in engineering))
        for job, description in zip(engineering, descriptions):
            if insensitive_search(r"5\s*days|no\s*exceptions", description):
                inperson_hybrid.append(job)
            else:
                potential_matches.append(job)
    print("Classification complete.")
    return potential_matches, inperson_hybrid, non_sde

# Util: Save results to file
def save_results_to_file(content, filepath):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

# Main logic
def main():
    print("Loading visited job IDs...")
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())
    new_jobs = []
    offset = 0
    while True:
        response = fetch_jobs(offset, recent_only=not visited_ids)
        jobs = extract_jobs(response)
        if not jobs:
            print("No more jobs returned from API.")
            break
        print(f"Processing {len(jobs)} jobs from offset {offset}...")
        # Check if all jobs in this page are new
        all_new = all(str(job.get("Id")) not in visited_ids for job in jobs)
        if all_new:
            new_jobs.extend(j for j in jobs if str(j.get("Id")) not in visited_ids)
            offset += 14
        else:
            # Only process jobs in this page that are not in visited, then stop
            new_jobs.extend(j for j in jobs if str(j.get("Id")) not in visited_ids)
            print("Encountered previously visited job(s), stopping further fetches.")
            break
    # Print and classify new jobs
    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        pm, ih, ns = classify_jobs(new_jobs)
        def print_jobs(title, jobs):
            if not jobs:
                return
            print(f"\n{title}:")
            output_lines.append(f"\n{title}:")
            for job in jobs:
                line = f"{job['Title']} : https://eeho.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/jobsearch/job/{job['Id']}/"
                print(line)
                output_lines.append(line)
        print_jobs("Potential matches", pm)
        print_jobs("Possible In-Person/Hybrid Only", ih)
        print_jobs("Potential Non SDE", ns)

    # Save results to file
    save_results_to_file("\n".join(output_lines), RESULTS_FILE)

    # Update visited file
    print(f"Updating visited jobs file with {len(new_jobs)} new job(s)...")
    now = datetime.now().isoformat()
    for job in new_jobs:
        jid = str(job["Id"])
        if jid not in visited:
            visited[jid] = {"visited": now}
    save_visited(VISITED_FILE, visited)
    print("Visited jobs file updated.")
    print("Done.")

if __name__ == "__main__":
    main()

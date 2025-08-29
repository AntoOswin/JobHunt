import requests
from datetime import datetime, timedelta, timezone

# Search queries for the APIs
search_queries = [
    "Software Engineer",
    "Senior Software Engineer",
    "Software Engineer 2",
    "Software Engineer II",
]

# Levels for the API
levels = [61, 62, 63, 64]

# Base URL for the API
base_url = "https://gcsservices.careers.microsoft.com/search/api/v1/search?lc=United%20States&d=Software%20Engineering{levels}&l=en_us&pg={page}&pgSz=20&o=Recent&flt=true"

# File to store job IDs
job_ids_file = "microsoft_sde_job_ids.txt"


def fetch_job_ids(url):
    response = requests.get(url)
    data = response.json()
    total_jobs = data["operationResult"]["result"]["totalJobs"]
    job_ids = []
    three_days_ago = datetime.now(timezone.utc) - timedelta(days=5)
    
    for job in data["operationResult"]["result"]["jobs"]:
        #if "intune" in job["properties"]["description"].lower(): print("INTUNE JOB: " + job["jobId"])
        posting_date = datetime.fromisoformat(job["postingDate"].replace("Z", "+00:00"))
        date_filters = posting_date >= three_days_ago 
        title_filters = "software" in job["title"].lower() and "engineer" in job["title"].lower() and not job["title"].lower().startswith("principal")
        role_type_filters = job["properties"]["roleType"] == "Individual Contributor"
        if date_filters and title_filters and role_type_filters:
            job_ids.append(job["jobId"])
    
    return job_ids, total_jobs

def read_existing_job_ids(file_path):
    try:
        with open(file_path, "r") as file:
            return set(file.read().splitlines())
    except FileNotFoundError:
        return set()

def write_job_ids(file_path, job_ids):
    with open(file_path, "a") as file:
        for job_id in job_ids:
            file.write(f"{job_id}\n")

def main():
    all_job_ids = set()
    levels_str = ''.join([f"&tl={level}" for level in levels])
    # for query in search_queries:
    page = 1
    while True:
        # url = base_url.format(query=query.lower().replace(" ", "%20"), levels=levels_str, page=page)
        url = base_url.format(levels=levels_str, page=page)
        # url = base_url
        print(url)
        job_ids, total_jobs = fetch_job_ids(url)
        all_job_ids.update(job_ids)
        if page * 20 >= total_jobs:
            break
        page += 1

    existing_job_ids = read_existing_job_ids(job_ids_file)
    new_job_ids = all_job_ids - existing_job_ids

    if new_job_ids:
        print("New job IDs found:")
        for job_id in new_job_ids:
            print(job_id)
        #write_job_ids(job_ids_file, new_job_ids)
    else:
        print("No new job IDs found.")

if __name__ == "__main__":
    main()
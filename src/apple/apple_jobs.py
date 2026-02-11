import requests
import json
import os
from datetime import datetime, timedelta, UTC

# Configurable variables
DAYS_LIMIT = 15

# Constants
API_URL = "https://jobs.apple.com/api/v1/search"
POST_BODY = {"query": "Software Engineer", "filters": {"locations": ["postLocation-state953"]}, "page": 1,
             "locale": "en-us", "sort": "newest", "format": {"longDate": "MMMM D, YYYY", "mediumDate": "MMM D, YYYY"}}
HEADERS = {"Content-Type": "application/json"}
RESPONSE_FILE = "apple_jobs_response.json"
VISITED_FILE = "apple_jobs_visited.json"
OUTPUT_FILE = "apple_jobs_last_results.txt"


# Load visited job IDs
def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
        return data if isinstance(data, dict) else {}


# Save visited job IDs
def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)


# Fetch jobs from API
def fetch_jobs(post_body):
    resp = requests.post(API_URL, headers=HEADERS, json=post_body)
    resp.raise_for_status()
    return resp.json()


# Extract jobs from API response
def extract_jobs(response):
    return response.get("res", {}).get("searchResults", [])


# Save results to file
def save_results_to_file(content, filepath):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)


def is_older_than_days(post_date_gmt, days_limit):
    try:
        post_date = datetime.strptime(post_date_gmt[:19], "%Y-%m-%dT%H:%M:%S").replace(tzinfo=UTC)
        return post_date < (datetime.now(UTC) - timedelta(days=days_limit))
    except Exception:
        return False


def main():
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())
    output_lines = []
    page = 1
    found_old_job = False
    all_new_jobs = []

    while True:
        post_body = POST_BODY.copy()
        post_body["page"] = page
        try:
            response = fetch_jobs(post_body)
        except Exception as e:
            print(f"Error fetching page {page}: {e}")
            break

        # Save the latest response (for the last page fetched)
        with open(RESPONSE_FILE, "w", encoding="utf-8") as f:
            json.dump(response, f, indent=2, ensure_ascii=False)

        jobs = extract_jobs(response)
        if not jobs:
            print(f"No results on page {page}. Stopping.")
            break

        for job in jobs:
            post_date_gmt = job.get("postDateInGMT")
            if post_date_gmt and is_older_than_days(post_date_gmt, DAYS_LIMIT):
                found_old_job = True
                break

        new_jobs = [job for job in jobs if job.get("positionId") not in visited_ids]
        for job in new_jobs:
            visited_ids.add(job.get("positionId"))
        all_new_jobs.extend(new_jobs)

        if found_old_job:
            print(f"Found job older than {DAYS_LIMIT} days on page {page}. Stopping.")
            break

        page += 1

    if not all_new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        print("New jobs posted:")
        for job in all_new_jobs:
            position_id = job["positionId"]
            transformed_title = job["transformedPostingTitle"]
            job_link = f"https://jobs.apple.com/en-us/details/{position_id}/{transformed_title}"
            line = f"{job['postingTitle']} : {job_link}"
            print(line)
            output_lines.append(line)

    save_results_to_file("\n".join(output_lines), OUTPUT_FILE)

    # Update visited file
    now = datetime.now().isoformat()
    for job in all_new_jobs:
        pid = job["positionId"]
        if pid not in visited:
            visited[pid] = {"visited": now}
    save_visited(VISITED_FILE, visited)


if __name__ == "__main__":
    main()

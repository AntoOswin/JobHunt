import requests
import json
import os

# Constants
API_URL = "https://jobs.apple.com/api/v1/search"
POST_BODY = {
    "query": "",
    "filters": {"locations": ["postLocation-SACMETRO"]},
    "page": 1,
    "locale": "en-us",
    "sort": "",
    "format": {"longDate": "MMMM D, YYYY", "mediumDate": "MMM D, YYYY"}
}
HEADERS = {"Content-Type": "application/json"}
RESPONSE_FILE = "apple_jobs_response.json"
VISITED_FILE = "apple_jobs_visited.json"
OUTPUT_FILE = "apple_jobs_last_results.txt"

# Load visited job IDs
def load_visited(filepath):
    if not os.path.exists(filepath):
        return set()
    with open(filepath, "r", encoding="utf-8") as f:
        return set(json.load(f))

# Save visited job IDs
def save_visited(filepath, job_ids):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(list(job_ids), f, indent=2)

# Fetch jobs from API
def fetch_jobs():
    resp = requests.post(API_URL, headers=HEADERS, json=POST_BODY)
    resp.raise_for_status()
    return resp.json()

# Extract jobs from API response
def extract_jobs(response):
    return response.get("res", {}).get("searchResults", [])

# Save results to file
def save_results_to_file(content, filepath):
    with open(filepath, "w", encoding="utf-8") as f:
        f.write(content)

def main():
    visited = load_visited(VISITED_FILE)
    # Fetch jobs
    response = fetch_jobs()
    # Save the latest response
    with open(RESPONSE_FILE, "w", encoding="utf-8") as f:
        json.dump(response, f, indent=2, ensure_ascii=False)
    jobs = extract_jobs(response)
    new_jobs = [job for job in jobs if job.get("positionId") not in visited]
    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        print("New jobs posted:")
        for job in new_jobs:
            position_id = job["positionId"]
            transformed_title = job["transformedPostingTitle"]
            job_link = f"https://jobs.apple.com/en-us/details/{position_id}/{transformed_title}"
            line = f"{job['postingTitle']} : {job_link}"
            print(line)
            output_lines.append(line)
        save_results_to_file("\n".join(output_lines), OUTPUT_FILE)
    # Update visited file
    if new_jobs:
        visited.update(job["positionId"] for job in new_jobs)
        save_visited(VISITED_FILE, visited)

if __name__ == "__main__":
    main()

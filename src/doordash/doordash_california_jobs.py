import curl_cffi.requests
import json
import os
import re
from datetime import datetime
from bs4 import BeautifulSoup
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from job_locations import matches_location

# Constants
BASE_URL = "https://careersatdoordash.com/wp-content/themes/external-job-board/theme/get-jobs.php?ajax=1&keyword=&location=&function=Software%20Engineering%7C&department=&level=&intern=&spage={page}"
VISITED_FILE = "doordash_california_jobs_visited.json"
OUTPUT_FILE = "doordash_california_last_results.txt"
TITLE_KEYWORDS = ["software", "developer", "engineer"]
def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data if isinstance(data, dict) else {}


def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=2)


def fetch_jobs_page(page):
    print(f"Fetching page {page}...")
    url = BASE_URL.format(page=page)
    resp = curl_cffi.requests.get(url, impersonate="chrome")
    resp.raise_for_status()
    return resp.json()


def extract_jobs(html_content):
    soup = BeautifulSoup(html_content, "html.parser")
    jobs = []
    for item in soup.find_all("div", class_="job-item"):
        # Extract title and URL from the title-container link
        title_div = item.find("div", class_="title-container")
        if not title_div:
            continue
        value_div = title_div.find("div", class_="value")
        if not value_div:
            continue
        a_tag = value_div.find("a", href=True)
        if not a_tag:
            continue
        title = a_tag.get_text(strip=True)
        job_url = a_tag["href"]
        url_match = re.search(r"/(\d+)/?$", a_tag["href"])
        if not url_match:
            continue
        job_url = f"https://job-boards.greenhouse.io/doordashusa/jobs/{url_match.group(1)}"

        # Extract job ID from the label div
        label_div = title_div.find("div", class_="label")
        if not label_div:
            continue
        label_text = label_div.get_text(strip=True)
        match = re.search(r"Job ID:\s*(\d+)", label_text)
        if not match:
            continue
        job_id = match.group(1)

        # Extract location
        location = ""
        loc_div = item.find("div", class_="location-container")
        if loc_div:
            loc_value = loc_div.find("div", class_="value-secondary")
            if loc_value:
                location = loc_value.get_text(strip=True)

        jobs.append({"id": job_id, "title": title, "url": job_url, "location": location})
    return jobs


def matches_title_filter(title):
    lower = title.lower()
    return any(kw in lower for kw in TITLE_KEYWORDS)


def matches_location_filter(location):
    return matches_location(location)


def main():
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())

    all_jobs = []
    prev_ids = set()
    page = 1

    while True:
        data = fetch_jobs_page(page)
        postings_html = data.get("postings", "")
        jobs = extract_jobs(postings_html)

        if not jobs:
            print(f"No jobs found on page {page}, stopping pagination.")
            break

        current_ids = {j["id"] for j in jobs}
        # Stop if the page returned the exact same set as previous page
        if current_ids == prev_ids:
            print(f"Page {page} returned duplicate results, stopping pagination.")
            break

        all_jobs.extend(jobs)
        prev_ids = current_ids
        page += 1

    # Deduplicate across pages
    seen = set()
    unique_jobs = []
    for job in all_jobs:
        if job["id"] not in seen:
            seen.add(job["id"])
            unique_jobs.append(job)

    # Filter by title keywords, location, and exclude already-visited
    new_jobs = [
        job for job in unique_jobs
        if matches_title_filter(job["title"])
        and matches_location_filter(job["location"])
        and job["id"] not in visited_ids
    ]

    # Build output
    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        for job in new_jobs:
            line = f"{job['title']} : {job['url']}"
            print(line)
            output_lines.append(line)

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(output_lines))

    # Update visited with all current matching jobs (even if previously visited)
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    for job in unique_jobs:
        if matches_title_filter(job["title"]) and matches_location_filter(job["location"]) and job["id"] not in visited:
            visited[job["id"]] = {"visited": now}
    save_visited(VISITED_FILE, visited)

    print(f"Done. {len(new_jobs)} new job(s) written to {OUTPUT_FILE}.")


if __name__ == "__main__":
    main()
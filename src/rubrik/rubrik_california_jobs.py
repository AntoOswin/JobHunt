import requests
import json
import os
import re
from datetime import datetime
from html.parser import HTMLParser

# Constants
BASE_URL = "https://www.rubrik.com"
CAREERS_URL = "https://www.rubrik.com/company/careers/departments/engineering"
RESPONSE_FILE = "rubrik_california_jobs_response.html"
VISITED_FILE = "rubrik_california_jobs_visited.json"
OUTPUT_FILE = "rubrik_california_last_results.txt"


class RubrikJobParser(HTMLParser):
    """Parse Rubrik careers HTML to extract California job listings."""

    def __init__(self):
        super().__init__()
        self.jobs = []
        self.current_location = None
        self.is_california = False
        self.in_location_title = False
        self.in_job_title = False
        self.current_job_url = None
        self.current_job_title = None

    def handle_starttag(self, tag, attrs):
        attrs_dict = dict(attrs)
        cls = attrs_dict.get("class", "")

        if tag == "h4" and "careers_section_listing_location_title" in cls:
            self.in_location_title = True
            self.current_location = ""

        if tag == "a" and "careers_section_listing_job_item_anchor" in cls:
            href = attrs_dict.get("href", "")
            if self.is_california and href:
                self.current_job_url = href
                self.current_job_title = None

        if tag == "p" and "careers_section_listing_job_item_title" in cls:
            if self.current_job_url is not None:
                self.in_job_title = True
                self.current_job_title = ""

    def handle_data(self, data):
        if self.in_location_title:
            self.current_location += data
        if self.in_job_title:
            self.current_job_title += data

    def handle_endtag(self, tag):
        if tag == "h4" and self.in_location_title:
            self.in_location_title = False
            location = self.current_location.strip()
            self.is_california = ", CA" in location
            self.current_location = location

        if tag == "p" and self.in_job_title:
            self.in_job_title = False
            if self.current_job_url and self.current_job_title:
                title = self.current_job_title.strip()
                href = self.current_job_url
                # Extract job id from href, e.g. /company/careers/departments/job.7484798.1929?reqId=10336
                match = re.search(r"job\.(\d+\.\d+)", href)
                job_id = match.group(1) if match else href
                full_url = BASE_URL + href if href.startswith("/") else href
                self.jobs.append({
                    "id": job_id,
                    "title": title,
                    "url": full_url,
                    "location": self.current_location,
                })
            self.current_job_url = None
            self.current_job_title = None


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


def fetch_careers_page():
    print(f"Fetching {CAREERS_URL}...")
    resp = requests.get(CAREERS_URL, headers={
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/avif,image/webp,image/apng,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.9",
        "Accept-Encoding": "gzip, deflate, br",
        "Connection": "keep-alive",
        "Sec-Fetch-Dest": "document",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
        "Sec-Fetch-User": "?1",
        "Upgrade-Insecure-Requests": "1",
    })
    resp.raise_for_status()
    return resp.text


def parse_jobs(html):
    parser = RubrikJobParser()
    parser.feed(html)
    return parser.jobs


def main():
    print("Loading visited job IDs...")
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())

    # Fetch the careers page
    html = fetch_careers_page()

    # Save response for debugging
    with open(RESPONSE_FILE, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"Response saved to {RESPONSE_FILE}")

    # Parse California jobs from the HTML
    ca_jobs = parse_jobs(html)
    print(f"Total California jobs found: {len(ca_jobs)}")

    # Deduplicate by job id
    seen = set()
    unique_jobs = []
    for job in ca_jobs:
        if job["id"] and job["id"] not in seen:
            seen.add(job["id"])
            unique_jobs.append(job)
    print(f"Unique jobs after dedup: {len(unique_jobs)}")

    # Find new jobs not in visited
    new_jobs = [job for job in unique_jobs if job["id"] not in visited_ids]
    print(f"New jobs (not previously visited): {len(new_jobs)}")

    # Build output
    output_lines = []
    if not new_jobs:
        output_lines.append("No new jobs found.")
        print("No new jobs found.")
    else:
        for job in new_jobs:
            line = f"{job['title']} : {job['url']}"
            print(line)
            output_lines.append(line)

    # Write results
    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(output_lines))
    print(f"Results written to {OUTPUT_FILE}")

    # Update visited with new jobs
    now = datetime.now().isoformat()
    for job in new_jobs:
        if job["id"]:
            visited[job["id"]] = {"visited": now}
    save_visited(VISITED_FILE, visited)
    print(f"Visited file updated with {len(new_jobs)} new job(s).")
    print("Done.")


if __name__ == "__main__":
    main()
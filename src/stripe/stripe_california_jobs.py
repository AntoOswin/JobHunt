import requests
import json
import os
import re
import math
from datetime import datetime
from html.parser import HTMLParser

# Constants
BASE_URL = "https://stripe.com/jobs/search?query=software&remote_locations=North+America--US+Remote&office_locations=North+America--San+Francisco+Bridge+HQ&office_locations=North+America--South+San+Francisco&view_type=list&skip={skip}"
RESPONSE_FILE = "stripe_california_jobs_response.json"
VISITED_FILE = "stripe_california_jobs_visited.json"
OUTPUT_FILE = "stripe_california_last_results.txt"
SKIP = 100
HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/144.0.0.0 Safari/537.36",
    "Accept": "application/json",
}


class JobLinkParser(HTMLParser):
    """Parse job listing links from Stripe's HTML response."""

    def __init__(self):
        super().__init__()
        self._in_link = False
        self._current_href = ""
        self._current_title = ""
        self.jobs = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            attrs_dict = dict(attrs)
            href = attrs_dict.get("href", "")
            if href.startswith("/jobs/listing/"):
                self._in_link = True
                self._current_href = href
                self._current_title = ""

    def handle_data(self, data):
        if self._in_link:
            self._current_title += data

    def handle_endtag(self, tag):
        if tag == "a" and self._in_link:
            self._in_link = False
            href = self._current_href
            title = self._current_title.strip()
            job_id = href.rstrip("/").split("/")[-1]
            job_url = f"https://stripe.com{href}"
            self.jobs.append({"id": job_id, "title": title, "url": job_url})


def load_visited(filepath):
    if not os.path.exists(filepath):
        return {}
    with open(filepath, "r", encoding="utf-8") as f:
        return json.load(f)


def save_visited(filepath, visited):
    with open(filepath, "w", encoding="utf-8") as f:
        json.dump(visited, f, indent=4)


def fetch_jobs(skip=0):
    url = BASE_URL.format(skip=skip)
    print(f"Fetching jobs with skip={skip}...")
    resp = requests.get(url, headers=HEADERS)
    resp.raise_for_status()
    return resp.json()


def parse_jobs_from_html(html):
    parser = JobLinkParser()
    parser.feed(html)
    return parser.jobs


def main():
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())

    all_jobs = []
    skip = 0

    while True:
        data = fetch_jobs(skip)

        with open(RESPONSE_FILE, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=4)

        html = data.get("html", "")
        jobs = parse_jobs_from_html(html)
        if not jobs:
            break

        all_jobs.extend(jobs)

        total = data.get("viewContext", {}).get("pagination", {}).get("total", 0)
        skip += SKIP
        if skip >= total:
            break

    # Deduplicate by job id (same job can appear for multiple locations)
    seen = set()
    unique_jobs = []
    for job in all_jobs:
        if job["id"] not in seen:
            seen.add(job["id"])
            unique_jobs.append(job)

    new_jobs = [job for job in unique_jobs if job["id"] not in visited_ids]

    output_lines = []
    if not new_jobs:
        print("No new jobs found.")
        output_lines.append("No new jobs found.")
    else:
        print(f"Found {len(new_jobs)} new job(s):")
        for job in new_jobs:
            line = f"{job['title']} : {job['url']}"
            print(line)
            output_lines.append(line)
            visited[job["id"]] = {"visited": datetime.now().isoformat()}

    with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(output_lines))

    save_visited(VISITED_FILE, visited)


if __name__ == "__main__":
    main()
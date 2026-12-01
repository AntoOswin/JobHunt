import requests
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
BASE_URL = "https://jobs.paloaltonetworks.com"
SEARCH_URL = f"{BASE_URL}/en/search-jobs/results"
SEARCH_FACETS = [
    ("6252001", 2, "United States", ""),
    ("Software Engineering", 5, "Software Engineering", "custom_fields.Department"),
    ("IT Software Engineer", 5, "IT Software Engineer", "custom_fields.Department"),
]
RESPONSE_FILE = "paloalto_california_jobs_response.json"
VISITED_FILE = "paloalto_california_jobs_visited.json"
OUTPUT_FILE = "paloalto_california_last_results.txt"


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


def fetch_page(page):
    params = {
        "ActiveFacetID": 0, "CurrentPage": page, "RecordsPerPage": 15,
        "Distance": 50, "RadiusUnitType": 0, "Keywords": "", "Location": "",
        "ShowRadius": "False", "IsPagination": "True" if page > 1 else "False",
        "CustomFacetName": "", "FacetTerm": "", "FacetType": 0,
        "SearchResultsModuleName": "Section 29 - Search Results",
        "SearchFiltersModuleName": "Section 29 - Search Filters",
        "SortCriteria": 0, "SortDirection": 0, "SearchType": 5,
        "PostalCode": "", "ResultsType": 0,
    }
    for index, (facet_id, facet_type, display, field) in enumerate(SEARCH_FACETS):
        for key, value in {
            "ID": facet_id, "FacetType": facet_type, "Count": 1,
            "Display": display, "IsApplied": "true", "FieldName": field,
        }.items():
            params[f"FacetFilters[{index}].{key}"] = value
    print(f"Fetching page {page}...")
    resp = requests.get(SEARCH_URL, params=params, headers={"Accept": "application/json"}, timeout=20)
    resp.raise_for_status()
    return resp.json()


def get_total_pages(results_html):
    soup = BeautifulSoup(results_html, "html.parser")
    section = soup.find("section", id="search-results")
    if section:
        total_pages = section.get("data-total-pages")
        if total_pages:
            return int(total_pages)
    return 1


def extract_jobs_from_html(results_html):
    soup = BeautifulSoup(results_html, "html.parser")
    jobs = []
    for li in soup.find_all("li", class_="section29__search-results-li"):
        a_tag = li.find("a", class_="section29__search-results-link", href=True)
        location = li.select_one(".section29__result-location")
        if not a_tag or not location or not matches_location(*location.stripped_strings):
            continue
        href = a_tag["href"]
        job_id = a_tag.get("data-job-id", "")
        h2 = a_tag.find("h2", class_="section29__search-results-job-title")
        title = h2.get_text(strip=True) if h2 else "Unknown Title"
        job_url = BASE_URL + href
        jobs.append({"id": job_id, "title": title, "url": job_url})
    return jobs


def main():
    print("Loading visited job IDs...")
    visited = load_visited(VISITED_FILE)
    visited_ids = set(visited.keys())

    all_jobs = []
    page = 1

    # Fetch first page to determine total pages
    data = fetch_page(page)

    # Save first response for debugging
    with open(RESPONSE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2)
    print(f"Response saved to {RESPONSE_FILE}")

    results_html = data.get("results", "")
    total_pages = get_total_pages(results_html)
    print(f"Total pages: {total_pages}")

    page_jobs = extract_jobs_from_html(results_html)
    all_jobs.extend(page_jobs)
    print(f"Page {page}: found {len(page_jobs)} jobs")

    for page in range(2, total_pages + 1):
        data = fetch_page(page)
        page_jobs = extract_jobs_from_html(data["results"])
        all_jobs.extend(page_jobs)
        print(f"Page {page}: found {len(page_jobs)} matching jobs")

    print(f"Total jobs extracted: {len(all_jobs)}")

    # Deduplicate by job id
    seen = set()
    unique_jobs = []
    for job in all_jobs:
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
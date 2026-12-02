from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collectors import main
from job_postings import Job


BASE_URL = "https://jobs.paloaltonetworks.com"

SEARCH_URL = f"{BASE_URL}/en/search-jobs/results"

SEARCH_FACETS = [
    ("6252001", 2, "United States", ""),
]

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


def jobs_from_page(data):
    soup = BeautifulSoup(data["results"], "html.parser")
    for row in soup.select(".section29__search-results-li"):
        link = row.select_one("a.section29__search-results-link[href]")
        location = row.select_one(".section29__result-location")
        if link and location:
            heading = link.select_one("h2")
            if heading:
                yield Job(link.get("data-job-id") or link["href"], heading.get_text(" ", strip=True),
                          urljoin(BASE_URL, link["href"]), tuple(location.stripped_strings))


def collect_jobs():
    first = fetch_page(1)
    yield from jobs_from_page(first)
    with ThreadPoolExecutor(max_workers=5) as executor:
        for page in executor.map(fetch_page, range(2, get_total_pages(first["results"]) + 1)):
            yield from jobs_from_page(page)


if __name__ == "__main__":
    main("paloalto")

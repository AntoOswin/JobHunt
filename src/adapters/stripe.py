import json
from itertools import count

import requests
from bs4 import BeautifulSoup

from src.engineering_jobs import request_session
from src.job_postings import Job, matches_locations


BASE_URL = "https://stripe.com/careers/search"


def find_index(node):
    """Nautilus stores object keys and values in parallel arrays."""
    if node["t"] == 10:
        fields = node["p"]
        for key, child in zip(fields["k"], fields["v"], strict=True):
            if key in ("jobIndexData", "openRoles"):
                return child
            found = find_index(child)
            if found is not None:
                return found
    elif node["t"] == 9:
        for item in node["a"]:
            found = find_index(item)
            if found is not None:
                return found


def unpack(node):
    if node["t"] == 10:
        fields = node["p"]
        return {key: unpack(value) for key, value in zip(fields["k"], fields["v"], strict=True)}
    if node["t"] == 9:
        return [unpack(item) for item in node["a"]]
    return node["s"]


def parse_index(html):
    page = BeautifulSoup(html, "html.parser")
    current = page.find(id="__NAUTILUS_HYDRATION_DATA__")
    if current:
        index = find_index(json.loads(current.string))
        if index is not None:
            return unpack(index)
    legacy = page.find(id="__NEXT_DATA__")
    if legacy:
        return json.loads(legacy.string)["props"]["pageProps"]["jobIndexData"]
    raise ValueError("Stripe job index was missing")


def fetch_jobs():
    response = requests.get(BASE_URL, timeout=25)
    response.raise_for_status()
    return parse_index(response.text)


def search_jobs(locations):
    """Stripe returns a separate hit per office. Merge eligible offices by posting ID."""
    selected = [item["value"] for item in locations
                if item["value"].startswith("North America--United States--")
                and matches_locations(item["label"])]
    if not selected:
        raise ValueError("Stripe returned no recognizable US location filters")
    jobs = {}
    seen = set()
    with request_session() as session:
        for number in count(1):
            response = session.get("https://stripe.com/-api/search/careers",
                                   params={"locations": selected, "page": number}, timeout=20)
            response.raise_for_status()
            page = response.json()
            if number == page["page"] == 1 and page["total"] == 0 and page["hits"] == []:
                return
            if page["page"] != number or not page["hits"]:
                raise ValueError(f"Incomplete Stripe search page {number}")
            for hit in page["hits"]:
                if hit["identifier"] in seen:
                    raise ValueError(f"Repeated Stripe hit on page {number}")
                seen.add(hit["identifier"])
                location = hit["location"]["name"]
                if location not in selected:
                    continue
                job_id = str(hit["greenhouseId"])
                entry = jobs.setdefault(job_id, (hit["title"], hit["slug"], []))
                entry[2].append(location.split("--")[-1])
            if len(seen) >= page["total"]:
                break
    for job_id, (title, slug, offices) in jobs.items():
        yield Job(job_id, title, f"https://stripe.com/careers/listing/{slug}/{job_id}", tuple(offices))


def collect_jobs():
    data = fetch_jobs()
    if "facets" in data:
        yield from search_jobs(data["facets"]["locations"])
        return
    locations = data["filters"]["locations"]
    for job in data["listings"]:
        names = []
        for index in job["locationIndices"]:
            location = locations[index]
            if location.get("countryCode") in (None, "US"):
                names.append(location["name"])
        job_id = str(job["greenhouseId"])
        url = f"https://stripe.com/careers/listing/{job['slug']}/{job_id}"
        yield Job(job_id, job["title"], url, tuple(names))

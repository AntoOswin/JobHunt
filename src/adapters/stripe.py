import json

import requests
from bs4 import BeautifulSoup

from src.job_postings import Job


BASE_URL = "https://stripe.com/careers/search"


def find_index(node):
    """Nautilus stores object keys and values in parallel arrays."""
    if node["t"] == 10:
        fields = node["p"]
        for key, child in zip(fields["k"], fields["v"], strict=True):
            if key == "jobIndexData":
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


def collect_jobs():
    data = fetch_jobs()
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

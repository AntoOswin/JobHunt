import json

import requests
from bs4 import BeautifulSoup
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collectors import main, write_text
from job_postings import Job


BASE_URL = "https://stripe.com/careers/search"

RESPONSE_FILE = "stripe_california_jobs_response.json"

def fetch_jobs():
    response = requests.get(BASE_URL, timeout=25)
    response.raise_for_status()
    page_data = BeautifulSoup(response.text, "html.parser").find(id="__NEXT_DATA__")
    if not page_data:
        raise ValueError("Stripe job index was missing")
    return json.loads(page_data.string)["props"]["pageProps"]["jobIndexData"]


def collect_jobs():
    data = fetch_jobs()
    write_text(RESPONSE_FILE, json.dumps(data, indent=2))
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


if __name__ == "__main__":
    main("stripe")

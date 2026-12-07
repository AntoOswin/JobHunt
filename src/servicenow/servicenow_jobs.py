import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from engineering_jobs import request_session
from job_postings import Job


KIRKLAND_URL = "https://careers.servicenow.com/locations/ams/kirkland-wa/"
POSTING_PATH = re.compile(r"/jobs/(jbr\d+)/[^/]+/?", re.IGNORECASE)


def parse_office_jobs(html):
    main = BeautifulSoup(html, "html.parser").find("main")
    if main is None or not main.find("h1", string=lambda title: title and "Kirkland" in title):
        raise ValueError("ServiceNow did not return its Kirkland office page")

    for card in main.select(".card-job"):
        link = card.select_one("h2 a[href]")
        if link is None:
            continue
        match = POSTING_PATH.fullmatch(link["href"])
        if match:
            locations = tuple(node.get_text(" ", strip=True) for node in card.select(".job-location-item"))
            yield Job(match[1].lower(), link.get_text(" ", strip=True), urljoin(KIRKLAND_URL, link["href"]), locations)


def collect_jobs():
    with request_session() as session:
        response = session.get(KIRKLAND_URL, timeout=20)
        response.raise_for_status()
        yield from parse_office_jobs(response.text)

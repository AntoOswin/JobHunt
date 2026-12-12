from urllib.parse import parse_qs, urljoin, urlsplit

from bs4 import BeautifulSoup

from src.engineering_jobs import request_session
from src.job_postings import Job


CAREERS_URL = "https://careers.snap.com/jobs"


def parse_results(html):
    jobs = []
    for table in BeautifulSoup(html, "html.parser").select("main table"):
        headers = [header.get_text(" ", strip=True).upper() for header in table.select("th")]
        if "ROLE" not in headers or "LOCATION" not in headers:
            continue
        role_index = headers.index("ROLE")
        location_index = headers.index("LOCATION")
        for row in table.select("tr"):
            cells = row.find_all("td", recursive=False)
            if len(cells) <= max(role_index, location_index):
                continue
            link = cells[role_index].select_one('a[href^="/job?"]')
            if link is None:
                continue
            job_id = parse_qs(urlsplit(link["href"]).query).get("id", [])
            if not job_id:
                continue
            # A bare "Washington" on this board also represents Washington, DC.
            locations = tuple(
                place for place in cells[location_index].get_text(" ", strip=True).split(";")
                if place.strip().casefold() != "washington"
            )
            jobs.append(Job(job_id[0], link.get_text(" ", strip=True), urljoin(CAREERS_URL, link["href"]), locations))
    if not jobs:
        raise ValueError("Snap Careers returned no recognizable job rows")
    return jobs


def collect_jobs():
    with request_session() as session:
        response = session.get(CAREERS_URL, timeout=20)
        response.raise_for_status()
        yield from parse_results(response.text)

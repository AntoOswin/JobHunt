from itertools import count
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from src.region import LABEL
from src.engineering_jobs import request_session
from src.job_postings import Job


CAREERS_URL = "https://www.google.com/about/careers/applications/"
SEARCH_URL = f"{CAREERS_URL}jobs/results/"
JOB_PATH = re.compile(r"jobs/results/(\d+)-[^?]+")
JOB_TITLE_PREFIX = "Learn more about "


def parse_results(html):
    main = BeautifulSoup(html, "html.parser").find("main")
    if main is None:
        raise ValueError("Google Careers returned no search results section")

    jobs = []
    for link in main.select(f'a[aria-label^="{JOB_TITLE_PREFIX}"][href]'):
        path = link["href"].split("?", 1)[0]
        match = JOB_PATH.fullmatch(path)
        if match:
            title = link["aria-label"].removeprefix(JOB_TITLE_PREFIX)
            jobs.append(Job(match[1], title, urljoin(CAREERS_URL, path), scope=f"{LABEL} listed"))
    if not jobs and not re.search(r"\b0 jobs matched\b|\bNo jobs matched\b", main.get_text(" ", strip=True)):
        raise ValueError("Google Careers returned no recognizable job cards")
    return jobs, main.select_one('a[aria-label="Go to next page"][href]') is not None


def collect_jobs():
    seen_pages = set()
    with request_session() as session:
        for number in count(1):
            response = session.get(SEARCH_URL, params={"location": f"{LABEL}, USA", "page": number}, timeout=20)
            response.raise_for_status()
            jobs, has_next = parse_results(response.text)
            page = frozenset(job.id for job in jobs)
            if page in seen_pages or (has_next and not page):
                raise ValueError(f"Google Careers returned an incomplete listing at page {number}")
            seen_pages.add(page)
            yield from jobs
            if not has_next:
                return

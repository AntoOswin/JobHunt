from itertools import count
import re
from time import sleep
from urllib.parse import urljoin

import requests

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


def fetch_page(session, number, seen_pages):
    params = {"location": f"{LABEL}, USA", "page": number}
    for attempt in range(2):
        try:
            response = session.get(SEARCH_URL, params=params, timeout=20)
            response.raise_for_status()
            jobs, has_next = parse_results(response.text)
            page = frozenset(job.id for job in jobs)
            if page in seen_pages or (has_next and not page) or (number > 1 and not page):
                raise ValueError("Repeated or empty results page")
            seen_pages.add(page)
            return jobs, has_next
        except (ValueError, requests.RequestException) as error:
            reason = f"Google Careers page {number}: {error}"
            # The shared HTTP adapter already handles retryable status codes.
            if attempt or isinstance(error, (requests.HTTPError, requests.exceptions.RetryError)):
                raise RuntimeError(reason) from error
            print(f"[WARN] {reason}. Retrying this page in 2s.")
            sleep(2)


def collect_jobs():
    seen_pages = set()
    with request_session() as session:
        session.headers.update({"Accept-Language": "en-US,en;q=0.9"})
        for number in count(1):
            jobs, has_next = fetch_page(session, number, seen_pages)
            yield from jobs
            if not has_next:
                return

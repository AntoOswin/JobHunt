from concurrent.futures import ThreadPoolExecutor
from urllib.parse import urljoin, urlsplit

from bs4 import BeautifulSoup

from career_site_jobs import NATIONWIDE_REMOTE
from engineering_jobs import request_session
from job_locations import washington_eligible_locations
from job_postings import Job, is_relevant_role, matches_locations


CAREERS = "https://apply.deloitte.com/en_US/careers/"
SEARCH_URL = CAREERS + "SearchJobs/"
# Deloitte rejects longer search expressions. Keep the queries short and deduplicate their results.
ROLE_SEARCHES = (
    '(software OR developer OR DevOps OR SRE OR "site reliability")',
    '("data engineer" OR "platform engineer" OR "cloud engineer" OR "infrastructure engineer")',
    '("security engineer" OR "systems engineer" OR "AI engineer" OR "machine learning" '
    'OR "data scientist" OR "solutions architect")',
)
# Washington is 690396 in Deloitte's State facet. These are the public search form's URL parameters.
WASHINGTON_FACET = {"3_147_3": '["690396"]', "3_147_3_format": "5912"}


PAGE_SIZE = 10


def search_page(params, offset):
    with request_session() as session:
        response = session.get(SEARCH_URL, params={
            **params, "jobSort": "relevancy", "jobRecordsPerPage": PAGE_SIZE, "jobOffset": offset,
        }, timeout=20)
        response.raise_for_status()
    page = BeautifulSoup(response.text, "html.parser")
    cards = page.select(".article__content--result")
    total = page.select_one(".jobListTotalRecords")
    if not cards or total is None:
        if offset == 0 and not cards and any(
            row.get_text(" ", strip=True) == "No jobs found" for row in page.select(".list__item__description")
        ):
            return set(), [], 0
        raise ValueError("Deloitte did not return its careers results")

    ids = set()
    jobs = []
    for card in cards:
        link = card.select_one('h3 a[href*="/JobDetail/"]')
        location = card.select(".article__header__text__subtitle span")
        if not link or len(location) < 3:
            raise ValueError("Deloitte returned a job without a detail link or location")
        title = link.get_text(" ", strip=True)
        job_url = urljoin(response.url, link["href"])
        job_id = urlsplit(job_url).path.rstrip("/").rsplit("/", 1)[-1]
        ids.add(job_id)
        if is_relevant_role(title):
            jobs.append(Job(job_id, title, job_url, (location[-1].get_text(" ", strip=True),)))
    return ids, jobs, int(total.get_text(strip=True))


def search_jobs(params):
    seen, jobs, total = search_page(params, 0)
    yield from jobs
    with ThreadPoolExecutor(max_workers=4) as pool:
        offsets = range(PAGE_SIZE, total, PAGE_SIZE)
        for ids, jobs, _ in pool.map(lambda start: search_page(params, start), offsets):
            if ids <= seen:
                raise ValueError("Deloitte repeated a search results page")
            seen.update(ids)
            yield from jobs


def posting_locations(html, listing_locations):
    page = BeautifulSoup(html, "html.parser")
    offices = tuple(node.get_text(" ", strip=True) for node in page.select(".article__header--locations p"))
    description = page.select_one(".article__content--wysiwyg") or page.find("main") or page
    body = description.get_text("\n", strip=True)
    locations = offices or listing_locations
    if NATIONWIDE_REMOTE.search(body):
        locations = (*locations, "United States (Remote)")
    return washington_eligible_locations(locations, body)


def verify_posting(job):
    if matches_locations(*job.locations) and not any("remote" in place.casefold() for place in job.locations):
        return job
    with request_session() as session:
        response = session.get(job.url, timeout=20)
        if response.status_code in (404, 410):
            return None
        response.raise_for_status()
    locations = posting_locations(response.content, job.locations)
    return Job(job.id, job.title, job.url, locations) if matches_locations(*locations) else None


def collect_jobs():
    queries = [{"search": f"remote AND {terms}"} for terms in ROLE_SEARCHES]
    queries.extend({"search": terms, **WASHINGTON_FACET} for terms in ROLE_SEARCHES)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results = pool.map(lambda params: list(search_jobs(params)), queries)
        unique = {job.id: job for jobs in results for job in jobs}
    with ThreadPoolExecutor(max_workers=5) as pool:
        for job in pool.map(verify_posting, unique.values()):
            if job is not None:
                yield job

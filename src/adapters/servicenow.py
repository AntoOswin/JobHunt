from concurrent.futures import ThreadPoolExecutor
import re
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

from bs4 import BeautifulSoup
import requests

from src.region import CALIFORNIA
from src.engineering_jobs import request_session
from src.job_postings import Job, matches_locations


CAREERS_URL = "https://careers.servicenow.com/"
KIRKLAND_URL = urljoin(CAREERS_URL, "locations/ams/kirkland-wa/")
POSTING_PATH = re.compile(r"/jobs/(jbr\d+)/([^/]+)/?", re.IGNORECASE)
ENGINEERING_SLUG = re.compile(
    r"software-(?:development-)?engineer|software-developer|site-reliability|platform-engineer|"
    r"infrastructure-engineer|cloud-engineer|full-stack-engineer|backend-engineer|devops"
)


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


def engineering_urls(sitemap):
    for entry in ElementTree.fromstring(sitemap).findall(".//{*}loc"):
        url = entry.text or ""
        parts = urlsplit(url)
        posting = POSTING_PATH.fullmatch(parts.path)
        if (
            parts.scheme == "https" and parts.netloc == "careers.servicenow.com" and posting
            and ENGINEERING_SLUG.search(posting[2]) and "intern" not in posting[2].split("-")
        ):
            yield url


def parse_posting(html, url):
    soup = BeautifulSoup(html, "html.parser")
    header = soup.select_one("main .hero-job")
    if header is None:
        return None
    heading = header.find("h1")
    locations = tuple(node.get_text(" ", strip=True) for node in header.select(".job-location-item"))
    if heading is None or not matches_locations(*locations):
        return None
    job_id = POSTING_PATH.fullmatch(urlsplit(url).path)[1]
    return Job(job_id.lower(), heading.get_text(" ", strip=True), url, locations)


def fetch_posting(url):
    response = requests.get(url, timeout=15)
    if response.status_code in (404, 410):
        return None
    response.raise_for_status()
    return parse_posting(response.text, url)


def collect_jobs():
    with request_session() as session:
        if not CALIFORNIA:
            office = session.get(KIRKLAND_URL, timeout=20)
            office.raise_for_status()
            yield from parse_office_jobs(office.text)
        sitemap = session.get(urljoin(CAREERS_URL, "sitemap.xml"), timeout=20)
        sitemap.raise_for_status()

    # The office landing page features only a handful of its current listings.
    urls = list(dict.fromkeys(engineering_urls(sitemap.content)))
    with ThreadPoolExecutor(max_workers=8) as pool:
        for job in pool.map(fetch_posting, urls):
            if job is not None:
                yield job

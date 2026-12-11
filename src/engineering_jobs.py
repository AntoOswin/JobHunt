import re
from collections import Counter
from html import unescape
from urllib.parse import urljoin

from bs4 import BeautifulSoup

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from job_locations import washington_eligible_locations, workday_location_ids
from job_postings import Job, matches_locations
from microsoft.microsoft_search import search_jobs as microsoft_search


def request_session(allowed_methods=Retry.DEFAULT_ALLOWED_METHODS):
    session = requests.Session()
    session.mount("https://", HTTPAdapter(max_retries=Retry(
        total=2, allowed_methods=allowed_methods, status_forcelist=(429, 502, 503, 504), backoff_factor=1,
    )))
    return session


VERCEL_US_OFFICES = {"austin", "new york city", "san francisco"}
VERCEL_REMOTE_OPTION = re.compile(
    r"\b(?:if you['’]re located beyond that distance,\s*the role is fully remote"
    r"|will be located onsite,\s*hybrid,\s*or remote)\b",
    re.IGNORECASE,
)


def vercel_offers_us_remote(location, description):
    mode, _, office_names = location.casefold().partition(" - ")
    offices = {office.strip() for office in office_names.split(",")}
    return mode == "hybrid" and offices <= VERCEL_US_OFFICES and bool(VERCEL_REMOTE_OPTION.search(description))


def greenhouse_jobs(board, previous_id_field=None, check_remote=False):
    url = f"https://boards-api.greenhouse.io/v1/boards/{board}/jobs"
    with request_session() as session:
        response = session.get(url + ("?content=true" if check_remote else ""), timeout=20)
        response.raise_for_status()
        jobs = response.json()["jobs"]
        previous_ids = Counter(job.get(previous_id_field) for job in jobs) if previous_id_field else {}
        for job in jobs:
            location = (job.get("location") or {}).get("name") or ""
            locations = (location,)
            posting_url = job["absolute_url"]
            if board == "amperity":
                # Open the job form Amperity embeds, without the careers index or its cookie prompt.
                posting_url = f"https://job-boards.greenhouse.io/embed/job_app?for=amperity&token={job['id']}"
            elif board == "elastic":
                # Elastic's country-only U.S. listing is its distributed office.
                if location == "United States":
                    locations = ("United States (Remote)",)
                posting_url = f"https://job-boards.greenhouse.io/elastic/jobs/{job['id']}"
            if check_remote:
                description = BeautifulSoup(unescape(job.get("content") or ""), "html.parser").get_text("\n", strip=True)
                locations = tuple(place for value in locations for place in value.split(";"))
                if board == "vercel" and vercel_offers_us_remote(location, description):
                    locations = (*locations, "Remote - United States")
                locations = washington_eligible_locations(locations, description)
            previous_id = job.get(previous_id_field) if previous_id_field else None
            # One requisition can have several listings. Carry over history
            # only when the previous ID identifies a single current posting.
            aliases = (str(previous_id),) if previous_id and previous_ids[previous_id] == 1 else ()
            yield Job(
                str(job["id"]), job["title"], posting_url, locations, previous_ids=aliases,
            )


def ashby_jobs(board, check_remote=False):
    url = f"https://api.ashbyhq.com/posting-api/job-board/{board}"
    with request_session() as session:
        response = session.get(url, timeout=25)
        response.raise_for_status()
        for job in response.json()["jobs"]:
            if not job["isListed"]:
                continue
            title = job["title"]
            locations = [job["location"], *(item["location"] for item in job.get("secondaryLocations") or [])]
            if job.get("isRemote"):
                # Some postings qualify a country-wide remote tag in the title.
                if title.casefold().rstrip().endswith(("(east coast)", "(east coast only)")):
                    continue
                locations = [
                    f"{location} (Remote)" if location.strip().lower() in {"united states", "usa", "us"} else location
                    for location in locations
                ]
            if check_remote:
                locations = washington_eligible_locations(locations, job.get("descriptionPlain") or "")
            yield Job(job["id"], title, job["jobUrl"], tuple(locations))


def workday_session(base_url, board, transport):
    if transport != "chrome":
        # Workday searches use POST but do not modify server state.
        return request_session(Retry.DEFAULT_ALLOWED_METHODS | {"POST"})
    from curl_cffi.requests import Session

    session = Session(impersonate="chrome")
    site = f"{base_url}/{board}"
    session.get(site, timeout=20)
    session.headers.update({
        "Referer": site,
        "Origin": base_url,
        "x-calypso-csrf-token": session.cookies.get("CALYPSO_CSRF_TOKEN", ""),
    })
    return session


def workday_jobs(tenant, host, board, queries=("",), transport="requests", *,
                 location_facet="locations", verify_posting=None, required_facet=None):
    base_url = f"https://{tenant}.{host}.myworkdayjobs.com"
    api_base = f"{base_url}/wday/cxs/{tenant}/{board}"
    page_size = 20
    seen_paths = set()
    incomplete_rows = 0
    with workday_session(base_url, board, transport) as session:
        def fetch_page(keyword, offset, facets):
            response = session.post(
                f"{api_base}/jobs",
                json={"appliedFacets": facets, "limit": page_size, "offset": offset, "searchText": keyword},
                timeout=20,
            )
            response.raise_for_status()
            return response.json()

        for keyword in queries:
            initial = fetch_page(keyword, 0, {})
            locations = workday_location_ids(initial, matches_locations, location_facet)
            if not locations:
                continue
            facets = {location_facet: locations}
            if required_facet is not None:
                parameter, label = required_facet
                values = workday_location_ids(initial, lambda descriptor: descriptor == label, parameter)
                if not values:
                    continue
                facets[parameter] = values
            page = fetch_page(keyword, 0, facets)
            # Workday omits the count on later pages and can wrap to page 1
            # after the final offset. Use the total from the first page.
            total = page["total"]
            offset = 0
            seen_pages = set()
            while True:
                postings = page["jobPostings"]
                paths = tuple(job.get("externalPath") for job in postings)
                page_key = tuple(
                    path or tuple(job.get("bulletFields") or ())
                    for job, path in zip(postings, paths)
                )
                if not paths or page_key in seen_pages:
                    if offset < total:
                        raise ValueError(f"{tenant} returned an incomplete listing at offset {offset}")
                    break
                seen_pages.add(page_key)
                for job, path in zip(postings, paths):
                    if job.keys() == {"bulletFields"}:
                        incomplete_rows += 1
                        continue
                    if not path or not job.get("title"):
                        raise ValueError(f"{tenant} returned a posting without a title or link at offset {offset}")
                    if path in seen_paths:
                        continue
                    seen_paths.add(path)
                    if verify_posting is not None:
                        detail = session.get(f"{api_base}{path}", timeout=20)
                        detail.raise_for_status()
                        if not verify_posting(detail.json()["jobPostingInfo"]):
                            continue
                    ids = job.get("bulletFields") or []
                    job_id = next((field for field in ids if path.endswith(f"_{field}")), None)
                    if not job_id:
                        job_id = ids[-1] if ids else path
                    yield Job(
                        job_id, job["title"], f"{base_url}/en-US/{board}{path}",
                        scope="WA or eligible U.S. remote",
                    )
                offset += len(postings)
                if (total and offset >= total) or (not total and len(postings) < page_size):
                    break
                page = fetch_page(keyword, offset, facets)
    if incomplete_rows:
        print(f"[WARN] {tenant} returned {incomplete_rows} Workday row(s) with only a requisition ID.")


def microsoft_jobs():
    base_url = "https://apply.careers.microsoft.com"
    with request_session() as session:
        for job in microsoft_search(session, "software engineering", sort_by="timestamp"):
            yield Job(
                str(job["id"]), job["name"], urljoin(base_url, job["positionUrl"]),
                scope="WA or eligible U.S. remote",
            )


if __name__ == "__main__":
    from collectors import main
    main()

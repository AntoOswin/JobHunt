import json
from urllib.parse import parse_qs, urljoin, urlsplit
import re

from bs4 import BeautifulSoup

from src.region import CALIFORNIA, LABEL
from src.career_response import career_json
from src.engineering_jobs import request_session
from src.job_locations import eligible_locations
from src.job_postings import Job, is_relevant_role, matches_locations


TALEO_BASE = "https://phf.tbe.taleo.net/phf02/ats/careers/v2/"
DISNEY_BASE = "https://www.disneycareers.com"
DISNEY_STATE = DISNEY_BASE + (
    "/en/location/california-jobs/391/6252001-5332921/3/" if CALIFORNIA
    else "/en/location/washington-jobs/391/6252001-5815135/3/"
)
DISNEY_REMOTE = DISNEY_BASE + "/en/search-jobs/remote/391/1"
NATIONWIDE_REMOTE = re.compile(
    r"\b(?:remote(?:ly)?|work from home)\b"
    r"(?:\s*[-–—:(]\s*|\s+(?:from anywhere in|anywhere in|in|within|across|throughout|from)\s+)"
    r"(?:the\s+)?(?:United States|U\.?S\.?A?)\b",
    re.IGNORECASE,
)


def taleo_jobs(organization, career_site):
    url = TALEO_BASE + "searchResults"
    params = {"cws": career_site, "org": organization}
    with request_session() as session:
        visited = set()
        while url and url not in visited:
            visited.add(url)
            response = session.get(url, params=params, timeout=20)
            response.raise_for_status()
            page = BeautifulSoup(response.content, "html.parser")
            rows = page.select(".oracletaleocwsv2-accordion-head-info")
            if not rows and "Positions Matched" not in page.get_text(" ", strip=True):
                raise ValueError(f"{organization} did not return its Taleo jobs listing")
            for row in rows:
                link = row.select_one("h4 a.viewJobLink[href]")
                locations = row.select("div[tabindex]")
                if link is None or not locations:
                    raise ValueError(f"{organization} returned a posting without a link or location")
                job_url = urljoin(response.url, link["href"])
                job_id = parse_qs(urlsplit(job_url).query)["rid"][0]
                yield Job(job_id, link.get_text(" ", strip=True), job_url, (locations[-1].get_text(" ", strip=True),))

            next_link = page.find("a", string=lambda value: value and value.strip().casefold() == "next", href=True)
            # Taleo leaves the ampersand in currentTime unescaped in pagination links.
            url = urljoin(response.url, next_link["href"].replace("\u00a4tTime=", "&currentTime=")) if next_link else ""
            params = None
        if url:
            raise ValueError(f"{organization} repeated a Taleo results page")


def disney_listing(session, search_url, *, state_search):
    page_number = 1
    while True:
        url = f"{search_url}{page_number}" if state_search else search_url
        response = session.get(url, params=None if state_search else {"p": page_number}, timeout=20)
        response.raise_for_status()
        page = BeautifulSoup(response.content, "html.parser").select_one("#search-results")
        if page is None or int(page.get("data-current-page", 0)) != page_number:
            raise ValueError(f"Disney did not return results page {page_number}")
        for link in page.select("a[data-job-id][href]"):
            heading = link.select_one("h2")
            location = link.select_one(".job-location")
            if heading is None or location is None:
                raise ValueError("Disney returned a posting without a title or location")
            yield Job(
                link["data-job-id"], heading.get_text(" ", strip=True), urljoin(DISNEY_BASE, link["href"]),
                (location.get_text(" ", strip=True),),
            )

        if page_number >= int(page["data-total-pages"]):
            return
        page_number += 1


def disney_jobs():
    with request_session() as session:
        visited = set()
        for job in disney_listing(session, DISNEY_STATE, state_search=True):
            visited.add(job.id)
            yield job

        for job in disney_listing(session, DISNEY_REMOTE, state_search=False):
            if job.id in visited or not is_relevant_role(job.title):
                continue
            if matches_locations(*job.locations):
                yield job
                continue

            # Disney's keyword results also contain on-site jobs. Confirm national
            # remote eligibility in the actual posting when the card doesn't say it.
            response = session.get(job.url, timeout=20)
            if response.status_code in (404, 410):
                continue
            response.raise_for_status()
            page = BeautifulSoup(response.content, "html.parser").find("main")
            if page is None:
                raise ValueError("Disney did not return the posting details")
            description = page.get_text("\n", strip=True)
            if NATIONWIDE_REMOTE.search(description):
                locations = eligible_locations(("United States (Remote)",), description)
                yield Job(job.id, job.title, job.url, locations)


def oracle_ce_jobs(base_url, site):
    url = f"{base_url}/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
    page_size = 100
    offset = 0
    with request_session() as session:
        while True:
            finder = f"findReqs;siteNumber={site},limit={page_size},offset={offset},sortBy=POSTING_DATES_DESC"
            response = session.get(url, params={
                "onlyData": "true", "expand": "requisitionList.secondaryLocations", "finder": finder,
            }, timeout=20)
            page = career_json(response, "Oracle")["items"][0]
            postings = page["requisitionList"]
            total = page["TotalJobsCount"]
            if not postings and offset < total:
                raise ValueError(f"{site} returned an incomplete Oracle recruiting page")
            for job in postings:
                job_id = str(job["Id"])
                locations = [job.get("PrimaryLocation") or ""]
                locations.extend(
                    place.get("Name") or place.get("LocationName") or place.get("GeographyName") or ""
                    for place in job.get("secondaryLocations") or []
                )
                if job.get("WorkplaceTypeCode") == "ORA_REMOTE":
                    locations = [
                        f"{place} (Remote)" if place in {"United States", "US", "USA"} else place
                        for place in locations
                    ]
                description = BeautifulSoup(job.get("ShortDescriptionStr") or "", "html.parser").get_text("\n", strip=True)
                locations = eligible_locations(locations, description)
                job_url = f"{base_url}/hcmUI/CandidateExperience/en/sites/{site}/job/{job_id}"
                yield Job(job_id, job["Title"], job_url, locations)

            offset += len(postings)
            if offset >= total:
                return


BYTEDANCE_CAREERS = "https://joinbytedance.com"
BYTEDANCE_FEED = "https://jobs.bytedance.com/api/v1/public/supplier"


def bytedance_location(city):
    parts = []
    while city:
        name = city.get("en_name")
        if name:
            parts.append(name)
        city = city.get("parent")
    return ", ".join(parts)


def bytedance_jobs():
    with request_session() as session:
        session.headers.update({
            "Origin": BYTEDANCE_CAREERS,
            "Accept-Language": "en-US",
            "website-path": "en",
        })

        def fetch(path, payload):
            response = session.post(BYTEDANCE_FEED + path, json=payload, timeout=20)
            response.raise_for_status()
            result = response.json()
            if result["code"] != 0:
                raise ValueError(f"ByteDance career feed returned status {result['code']}")
            return result["data"]

        filters = fetch("/config/job/filters", {})
        experienced_ids = [
            role["id"] for role in filters["recruitment_type_list"]
            if role.get("en_name") == "Experienced"
        ]
        if not experienced_ids:
            raise ValueError("ByteDance did not return its Experienced recruitment filter")
        state_codes = [
            city["code"] for city in filters["city_list"]
            if matches_locations(bytedance_location(city))
        ]
        searches = [("", state_codes)] if state_codes else []
        # A U.S. remote posting can appear outside the selected city facet.
        searches.append(("remote", []))
        for keyword, codes in searches:
            offset = 0
            while True:
                page = fetch("/search/job/posts", {
                    "keyword": keyword, "limit": 50, "offset": offset, "location_code_list": codes,
                    "recruitment_id_list": experienced_ids, "job_category_id_list": [],
                    "subject_id_list": [], "tag_id_list": [],
                })
                rows = page["job_post_list"] or []
                total = page["count"]
                if not rows and offset < total:
                    raise ValueError("ByteDance returned an incomplete jobs page")
                for row in rows:
                    job_id = str(row["id"])
                    city = bytedance_location(row.get("city_info"))
                    # National remote eligibility must be stated in the posting.
                    detail = "\n".join(
                        row.get(field) or "" for field in ("description", "responsibility", "job_description")
                    )
                    locations = (city, "United States (Remote)") if NATIONWIDE_REMOTE.search(detail) else (city,)
                    locations = eligible_locations(locations, detail)
                    yield Job(job_id, row["title"], f"{BYTEDANCE_CAREERS}/search/{job_id}", locations)

                offset += len(rows)
                if offset >= total:
                    break


UKG_CAREERS = "https://apply.ukg.com"


def ukg_locations(position):
    locations = position.get("locations") or ()
    if position.get("workLocationOption") in {"remote", "remote_local"}:
        return tuple(
            "United States (Remote)" if place.strip().casefold() in {"united states", "us", "usa"} else place
            for place in locations
        )
    return tuple(locations)


def ukg_jobs():
    seen = set()
    with request_session() as session:
        for search_location in (f"{LABEL}, United States", "Remote"):
            offset = 0
            page_ids = set()
            while True:
                response = session.get(f"{UKG_CAREERS}/api/pcsx/search", params={
                    "domain": "ukg.com", "query": "", "location": search_location, "start": offset,
                }, timeout=20)
                response.raise_for_status()
                data = response.json()["data"]
                positions = data["positions"]
                ids = {position["id"] for position in positions}
                if not ids - page_ids and offset < data["count"]:
                    raise ValueError("UKG returned an incomplete or repeated results page")
                page_ids.update(ids)
                for position in positions:
                    title = position["name"]
                    job_id = position["id"]
                    locations = ukg_locations(position)
                    if job_id in seen or not is_relevant_role(title) or not matches_locations(*locations):
                        continue
                    seen.add(job_id)
                    url = urljoin(UKG_CAREERS, position["positionUrl"])
                    if any("remote" in place.casefold() for place in locations):
                        detail = session.get(url, timeout=20)
                        if detail.status_code in (404, 410):
                            continue
                        detail.raise_for_status()
                        soup = BeautifulSoup(detail.content, "html.parser")
                        description = soup.select_one('script[type="application/ld+json"]')
                        if description is None:
                            raise ValueError("UKG did not return the remote posting details")
                        posting = json.loads(description.get_text())
                        description = BeautifulSoup(posting.get("description") or "", "html.parser").get_text("\n", strip=True)
                        locations = eligible_locations(locations, description)
                    yield Job(str(job_id), title, url, locations)
                offset += len(positions)
                if offset >= data["count"]:
                    break

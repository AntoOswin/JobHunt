import json
from datetime import datetime
import re

import requests
from bs4 import BeautifulSoup
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collectors import main, write_text
from job_locations import is_washington
from job_postings import Job


BASE_URL = "https://www.atlassian.com/endpoint/careers/listings"

DETAIL_URL = "https://www.atlassian.com/company/careers/details/{}"

RESPONSE_FILE = Path("atlassian_jobs_response.json")

US = r"(?:united states|usa?)"

US_REMOTE = re.compile(
    rf"\bremote(?:ly)?(?:[- ]friendly)?\s*(?:[-,:()]\s*)?"
    rf"(?:(?:from|across|anywhere|within|in|throughout|all|the)\s+)*{US}\b"
    rf"(?!\s+(?:central|eastern|east|time zone\b))"
    rf"|\b{US}\s*(?:[-,()]\s*)?remote\b"
    rf"|\bremote\b[^.;]{{0,100}}\b{US}\s+(?:pacific|mountain|west coast)\b",
    re.IGNORECASE,
)

LOCATION_REQUIREMENT = re.compile(
    r"\b(?:location\s*:|(?:role|position)\s+(?:is |will be )?(?:based|located) in|"
    r"(?:role|position)\s+requires you to be (?:based|located) in|"
    r"(?:candidates?|you)\s+must (?:be (?:based|located) in|reside in))\s*([^.;!?]+)",
    re.IGNORECASE,
)

WASHINGTON_EXCLUSION = re.compile(
    r"\b(?:exclud(?:es|ing)|except|not (?:available|eligible) in)\s+(?:the state of\s+)?washington\b",
    re.IGNORECASE,
)

def fetch_jobs():
    response = requests.get(BASE_URL, timeout=20)
    response.raise_for_status()
    return response.json()

def role_location(job):
    locations = job.get("locations") or []
    washington = any(is_washington(location) for location in locations)
    has_us_location = washington or any(
        re.search(r"\bunited states\b|^remote\s*-\s*americas\s*-\s*remote$", location, re.IGNORECASE)
        or US_REMOTE.search(location)
        for location in locations
    )
    if not has_us_location:
        return None

    description = " ".join(
        BeautifulSoup(job.get(field) or "", "html.parser").get_text(" ", strip=True)
        for field in ("overview", "responsibilities", "qualifications")
    )
    description = re.sub(r"\bu\.s\.(?:a\.)?", "US", description, flags=re.IGNORECASE)
    if WASHINGTON_EXCLUSION.search(description):
        return None

    remote = any(US_REMOTE.search(location) for location in locations) or US_REMOTE.search(description)
    for requirement in LOCATION_REQUIREMENT.finditer(description):
        sentence_start = max(description.rfind(mark, 0, requirement.start()) for mark in ".;!?") + 1
        location_sentence = description[sentence_start:requirement.end()]
        if not is_washington(requirement[1]) and not US_REMOTE.search(location_sentence):
            return None

    if remote:
        return "U.S. remote"
    if washington:
        return "Washington listed"
    return None

def updated_at(job):
    stamp = (job.get("portalJobPost") or {}).get("updatedDate") or ""
    try:
        return datetime.strptime(stamp, "%Y-%m-%d %I:%M %p")
    except ValueError:
        return datetime.min


def collect_jobs():
    jobs = fetch_jobs()
    write_text(RESPONSE_FILE, json.dumps(jobs, indent=2, ensure_ascii=False))
    for job in sorted(jobs, key=updated_at, reverse=True):
        title = job.get("title") or ""
        if job.get("category") in {"Interns", "Graduates"}:
            continue
        scope = role_location(job)
        if scope:
            job_id = str(job["id"])
            yield Job(job_id, title, DETAIL_URL.format(job_id), scope=scope)


if __name__ == "__main__":
    main("atlassian")

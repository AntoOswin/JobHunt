import argparse
import json
from datetime import datetime
from pathlib import Path
import re
import sys

import requests
from bs4 import BeautifulSoup

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from job_locations import is_washington


BASE_URL = "https://www.atlassian.com/endpoint/careers/listings"
DETAIL_URL = "https://www.atlassian.com/company/careers/details/{}"
VISITED_FILE = Path("atlassian_jobs_visited.json")
RESULTS_FILE = Path("atlassian_last_results.txt")
RESPONSE_FILE = Path("atlassian_jobs_response.json")
ENGINEERING_CATEGORIES = {"Engineering", "Security", "Analytics & Data Science", "Atlassian Corporate Engineering (ACE)"}
ENGINEERING_TITLE = re.compile(r"\b(?:engineer|developer|sre)\b", re.IGNORECASE)
OTHER_ROLES = re.compile(r"\b(?:intern|graduate|manager|director|head|advocacy|advocate|support)\b", re.IGNORECASE)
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


def eligible_jobs(jobs):
    for job in sorted(jobs, key=updated_at, reverse=True):
        title = job.get("title") or ""
        if job.get("category") not in ENGINEERING_CATEGORIES:
            continue
        if not ENGINEERING_TITLE.search(title) or OTHER_ROLES.search(title):
            continue
        location = role_location(job)
        if location:
            yield str(job["id"]), title, location


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--all-current", action="store_true", help="Include every current matching posting")
    args = parser.parse_args()
    visited = json.loads(VISITED_FILE.read_text(encoding="utf-8")) if VISITED_FILE.exists() else {}

    jobs = fetch_jobs()
    RESPONSE_FILE.write_text(json.dumps(jobs, indent=2, ensure_ascii=False), encoding="utf-8")
    lines = []
    now = datetime.now().isoformat()
    for job_id, title, location in eligible_jobs(jobs):
        if args.all_current or job_id not in visited:
            lines.append(f"{title} [{location}] : {DETAIL_URL.format(job_id)}")
        visited.setdefault(job_id, {"visited": now})
    RESULTS_FILE.write_text("\n".join(lines) if lines else "No new jobs found.", encoding="utf-8")
    VISITED_FILE.write_text(json.dumps(visited, indent=2), encoding="utf-8")
    print(f"Atlassian: {len(lines)} postings written")


if __name__ == "__main__":
    main()

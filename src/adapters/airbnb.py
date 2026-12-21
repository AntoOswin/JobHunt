"""Use the actual posting's location and remote policy, not a global workplace tag."""

from html import unescape
import re

from bs4 import BeautifulSoup

from src.engineering_jobs import request_session
from src.job_locations import eligible_locations, in_state
from src.job_postings import Job
from src.region import LABEL


FEED = "https://boards-api.greenhouse.io/v1/boards/airbnb/jobs"
REMOTE_POLICY = re.compile(
    r"\b(?:US|United States)\s*[-–:]?\s*remote(?: eligible)?\b"
    r"|\bremote (?:work )?(?:within|in|across|anywhere in) (?:the )?(?:US|United States)\b",
    re.I,
)
REQUIRED_OFFICE = re.compile(
    r"(?:need(?:s)? to be based|must (?:live|reside|be based|be located)|required to be based)"
    r"\s+(?:either )?(?:in|within|near)\s+([^.!?\n]+)", re.I,
)


def posting_scope(location, description):
    policy = re.split(r"your location\s*:?", description, flags=re.I)[-1]
    policy = re.sub(r"\bU\.S\.", "US", policy, flags=re.I)
    for place in REQUIRED_OFFICE.findall(policy):
        if re.search(r"a state where Airbnb|United States|\bUS\b", place, re.I):
            continue
        if not in_state(place):
            return None
    if in_state(location):
        return f"{LABEL} listed"
    if re.search(r"\bnot (?:US\s*[-–:]?\s*)?remote\b|not eligible for remote", policy, re.I):
        return None
    if REMOTE_POLICY.search(policy) and eligible_locations(("Remote - US",), policy):
        if location.casefold() in {"united states", "usa", "us"} or "remote" in location.lower():
            return "U.S. remote"
        return f"U.S. remote - listed in {location}" if location else "U.S. remote"
    return None


def collect_jobs():
    with request_session() as session:
        response = session.get(FEED, params={"content": "true"}, timeout=20)
        response.raise_for_status()
        for item in response.json()["jobs"]:
            location = item["location"]["name"].strip()
            body = BeautifulSoup(unescape(item["content"]), "html.parser").get_text(" ", strip=True)
            scope = posting_scope(location, body)
            if scope:
                yield Job(str(item["id"]), item["title"], item["absolute_url"], scope=scope)

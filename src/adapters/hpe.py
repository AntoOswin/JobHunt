import re

from bs4 import BeautifulSoup

from src.engineering_jobs import workday_jobs
from src.job_postings import matches_locations


REQUIRED_OFFICE = re.compile(
    r"\b(?:hybrid|on[- ]?site) schedule in (?:our|the) (.+?) office\b",
    re.IGNORECASE,
)


def accepts_posting(posting):
    if posting.get("canApply") is False:
        return False
    description = BeautifulSoup(posting.get("jobDescription") or "", "html.parser").get_text(" ", strip=True)
    # A role can be tagged with several states but still require a specific office.
    return all(matches_locations(office) for office in REQUIRED_OFFICE.findall(description))


def collect_jobs():
    yield from workday_jobs("hpe", "wd5", "Jobsathpe", verify_posting=accepts_posting)

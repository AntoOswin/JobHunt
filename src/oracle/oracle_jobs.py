from concurrent.futures import ThreadPoolExecutor
from itertools import chain

import requests
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from career_response import career_json
from collectors import main
from job_postings import Job


API_URL = "https://eeho.fa.us2.oraclecloud.com/hcmRestApi/resources/latest/recruitingCEJobRequisitions"
PAGE_SIZE = 100
US_LOCATION_ID = 300000000149325
EXPAND = "requisitionList.workLocation,requisitionList.otherWorkLocations,requisitionList.secondaryLocations,flexFieldsFacet.values,requisitionList.requisitionFlexFields"
FACETS = "LOCATIONS;WORK_LOCATIONS;WORKPLACE_TYPES;TITLES;CATEGORIES;ORGANIZATIONS;POSTING_DATES;FLEX_FIELDS"
JOB_URL = "https://eeho.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/jobsearch/job/{}/"


def fetch_page(offset):
    finder = (
        f"findReqs;siteNumber=CX_45001,facetsList={FACETS},limit={PAGE_SIZE},keyword=,"
        f"locationId={US_LOCATION_ID},sortBy=POSTING_DATES_DESC,offset={offset}"
    )
    response = requests.get(API_URL, params={"onlyData": "true", "expand": EXPAND, "finder": finder}, timeout=20)
    return career_json(response, "Oracle")["items"][0]


def collect_jobs():
    first = fetch_page(0)
    total = first["TotalJobsCount"]
    page_size = len(first["requisitionList"])
    if not total:
        return
    if not page_size:
        raise ValueError("Oracle reported U.S. matches but returned no jobs")
    with ThreadPoolExecutor(max_workers=5) as executor:
        pages = executor.map(fetch_page, range(page_size, total, page_size))
        for page in chain((first,), pages):
            for job in page["requisitionList"]:
                job_id = str(job["Id"])
                yield Job(job_id, job["Title"], JOB_URL.format(job_id), scope="U.S. nationwide search")


if __name__ == "__main__":
    main("oracle")

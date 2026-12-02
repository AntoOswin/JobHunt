import requests
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from collectors import main
from job_postings import Job


BASE_URL = "https://wtcfns.hubspot.com/careers/graphql"

PAYLOAD = {"operationName": "Jobs", "variables": {"departmentIds": [],
                                                  "officeIds": [], "languages": ["English"],
                                                  "roleTypes": []},
           "query": "query Jobs($departmentIds: [Int], $officeIds: [Int], $languages: [String], $roleTypes: [String], $searchQuery: String) {\n  jobs(departmentIds: $departmentIds, officeIds: $officeIds, languages: $languages, roleTypes: $roleTypes, searchQuery: $searchQuery) {\n    id\n    title\n    department {\n      name\n      id\n      __typename\n    }\n    office {\n      id\n      location\n      __typename\n    }\n    location {\n      name\n      __typename\n    }\n    __typename\n  }\n}\n"}

JOB_URL = "https://www.hubspot.com/careers/jobs/{job_id}"

def fetch_jobs():
    resp = requests.post(BASE_URL, json=PAYLOAD, timeout=20)
    resp.raise_for_status()
    return resp.json()


def collect_jobs():
    for job in fetch_jobs()["data"]["jobs"]:
        job_id = str(job["id"])
        locations = ((job.get("location") or {}).get("name") or "", (job.get("office") or {}).get("location") or "")
        yield Job(job_id, job["title"], JOB_URL.format(job_id=job_id), locations)


if __name__ == "__main__":
    main("hubspot")

from pathlib import Path

import requests

from src.adapters.microsoft import search_jobs


def report_new_ids(queries, keep_job, history_name, *, save_history=False):
    history = Path("output", "washington", "microsoft", history_name)
    existing_ids = set(history.read_text(encoding="utf-8").splitlines()) if history.exists() else set()
    with requests.Session() as session:
        job_ids = {
            str(job.get("displayJobId") or job["id"])
            for query in queries
            for job in search_jobs(session, query)
            if keep_job(job)
        }
    new_ids = sorted(job_ids - existing_ids)
    if not new_ids:
        print("No new job IDs found.")
        return
    print("New job IDs found:")
    print("\n".join(new_ids))
    if save_history:
        history.parent.mkdir(parents=True, exist_ok=True)
        with history.open("a", encoding="utf-8") as stream:
            stream.writelines(f"{job_id}\n" for job_id in new_ids)

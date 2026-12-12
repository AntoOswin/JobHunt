from datetime import datetime, timedelta, timezone

from tools.microsoft.report import report_new_ids


def main():
    cutoff = (datetime.now(timezone.utc) - timedelta(days=5)).timestamp()

    def keep_job(job):
        title = job["name"].lower()
        return (
            (job.get("postedTs") or 0) >= cutoff
            and job.get("department") == "Software Engineering"
            and "software" in title and "engineer" in title
            and not title.startswith("principal") and "manager" not in title
        )

    report_new_ids(("software engineering",), keep_job, "microsoft_sde_job_ids.txt")


if __name__ == "__main__":
    main()

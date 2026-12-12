from tools.microsoft.report import report_new_ids


def main():
    def keep_job(job):
        return (
            job.get("department") == "Security Engineering"
            and not job["name"].lower().startswith("principal")
        )

    report_new_ids(("security engineering",), keep_job, "microsoft_sec_job_ids.txt")


if __name__ == "__main__":
    main()

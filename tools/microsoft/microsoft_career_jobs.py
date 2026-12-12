from tools.microsoft.report import report_new_ids


def main():
    report_new_ids(
        ("Data Scientist", "Scientist", "Applied Scientist"),
        lambda job: not job["name"].lower().startswith("principal"),
        "microsoft_job_ids.txt",
        save_history=True,
    )


if __name__ == "__main__":
    main()

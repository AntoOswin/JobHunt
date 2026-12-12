from src.engineering_jobs import workday_jobs


def collect_jobs():
    # Red Hat publishes its state and province locations under Workday facet "b".
    yield from workday_jobs("redhat", "wd5", "Jobs", location_facet="b", required_facet=("d", "Engineering"))

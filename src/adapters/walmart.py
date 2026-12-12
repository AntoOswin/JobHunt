from src.engineering_jobs import workday_jobs


def collect_jobs():
    yield from workday_jobs("walmart", "wd504", "WalmartExternal", location_facet="locationRegionStateProvince")

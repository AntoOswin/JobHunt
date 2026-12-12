# Job Hunt Automation

The report collects current engineering and adjacent technical openings from company career sites. It targets Washington and U.S. remote openings. Oracle is searched nationwide. Microsoft is disabled in Vikram's report.

## Specifications

Update the relevant spec and acceptance criteria before changing JobHunt. The setup instructions below cover the current Washington branch. The specs also define the proposed shared-profile release.

1. [Business requirements and one-pager](docs/specs/01-business-one-pager.md)
2. [Product requirements](docs/specs/02-product-requirements.md)
3. [Design and UX specification](docs/specs/03-design-ux.md)
4. [Technical specification and RFC](docs/specs/04-technical-rfc.md)
5. [Acceptance criteria and test plan](docs/specs/05-acceptance-test-plan.md)
6. [Runbook and release plan](docs/specs/06-runbook-release-plan.md)

## Run the report

From the project directory in PowerShell, set up the Python environment and run the report.

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe generate_html.py
```

The default run shows newly seen postings. Run `generate_html.py --all-current` with the same Python executable to include every current match. Both modes keep the existing seen-job history in `output/washington/collectors/` and archive earlier reports in `output/archives/`.

While a run is in progress, the bar names active employers, with `+N` for any others. The last employer gets a running timer. Use `--verbose` for individual durations and collector output, or `--no-browser` to save the report without opening Chrome. Both options still update seen-job history.

The report opens `output/jobhunt_results.html` in Google Chrome, and job links open in the same profile. On a laptop with multiple Chrome profiles, set `$env:JOBHUNT_CHROME_PROFILE = "Profile 1"` before running the report. Use the final folder name shown under **Profile Path** on that profile's `chrome://version` page. For Oracle applications, see the [Oracle Apply Helper setup guide](docs/oracle-apply-helper.md) for Chrome installation, Auto mode, and verification screenshots.

## Collectors

Register each employer in `src/collectors.py`. Workday, Greenhouse, and Ashby use the shared adapters in `src/engineering_jobs.py`. For a company with its own API, supply a `collect_jobs()` adapter that yields the `Job` records defined in `src/job_postings.py`. The registry runner applies the common role and geography filters, deduplicates postings, and saves the results and history. Company-specific adapters live in `src/adapters/<key>.py`. The old per-company launchers are replaced by one command from the repository root.

```powershell
.\venv\report-runtime\Scripts\python.exe -m src.collectors oracle --state-dir output/check-oracle --all-current
```

Omitting `--state-dir` uses the same history and results as a regular run for that employer. Some state filenames still say California or Folsom to preserve seen IDs. Search eligibility comes from the active code. Historical snapshots remain on `main`. Standalone tools are under `tools/`, including the Uber bookmarklet and optional Microsoft searches (for example, `python -m tools.microsoft.microsoft_software_careers`).

Adapters use live location facets or all available posting locations, including secondary locations. The shared role filter includes software, platform, cloud, infrastructure, data, security, and reliability roles across seniority levels. U.S. remote postings can have additional state eligibility rules in the job details. Atlassian also checks the posting's location requirements and uses its canonical job details link.

Edit `templates/jobhunt_template.html` and `static/style.css` to customize the report.

# Job Hunt Automation Project

## Project Intent
This project automates the process of collecting, filtering, and presenting job postings from multiple major tech companies. It is designed to help job seekers quickly view and compare new job opportunities from various sources in a single, styled HTML report.

## How It Works
- Company collectors fetch job postings from career APIs or public job boards.
- The main script, `generate_html.py`, runs all these job scripts, collects their results, and generates a unified HTML report.
- The HTML report is styled and archived automatically, so you always have a history of previous results.

## Usage

From the project directory in PowerShell, set up the Python environment and run the report.

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe generate_html.py
```

The report opens `output/jobhunt_results.html` in the installed Google Chrome. Job links open in new tabs in the same Chrome profile. Chrome normally picks its current profile. If the laptop has multiple Chrome profiles, set `$env:JOBHUNT_CHROME_PROFILE = "Profile 1"` before running the report, using the last folder name shown under **Profile Path** in that profile's `chrome://version` page.

Vikram's report records seen jobs under `output/washington/collectors/` and archives previous HTML reports under `output/archives/`. A job is marked as seen when the collector reports it. Applications are submitted manually.

## Washington search

| Collectors | Location filter |
| --- | --- |
| Intel, CrowdStrike, Nvidia, Salesforce | Resolve Washington and eligible remote locations from the live Workday location facets. |
| Airbnb and Meta | Send location and remote filters to the career sites. |
| AMD, Apple, HubSpot and Palo Alto Networks | Search the broader feed, then select Washington or eligible remote listings from the response. |
| Atlassian | Uses Washington locations and explicit U.S. remote eligibility. Links go to the employer’s job details. |
| Databricks, DoorDash, Lyft, Palantir, Rubrik, Snowflake, Stripe and Uber | Read the published listings and match Washington and eligible remote locations. |
| Oracle | Searches nationwide. On a fresh history, it starts with postings from the past seven days. |
| CoreWeave, Flexe, GitLab, Grafana Labs | Read their Greenhouse boards and match Washington or explicitly U.S. remote technical roles. |
| Crusoe, OpenAI, Spring Health, Temporal | Read their Ashby boards, including secondary job locations. |
| Expedia Group, F5, T-Mobile | Use live Workday location facets before filtering technical job titles. |
| Microsoft | Searches the public careers API for Washington and eligible remote software engineering postings, newest first. |

The added engineering collectors focus on individual-contributor roles in software, cloud infrastructure, compute, networking, platform, automation, and reliability. The three standalone Microsoft scripts also use Microsoft's current careers API and target Washington and eligible U.S. remote roles. Microsoft's current experience categories have no exact equivalent to the former numeric levels.

## Script Overview

### Main Orchestration
- **generate_html.py**
  - Runs all job scripts
  - Reads their output files
  - Generates a styled HTML report using a template and CSS
  - Archives previous reports

### Company Job Scripts
- **oracle/oracle_jobs.py**: Fetches and classifies Oracle job postings, including hybrid/in-person filtering.
- **intel/intel_folsom_jobs.py**: Fetches Intel jobs using live Washington and remote location facets.
- **airbnb/airbnb_jobs.py**: Scrapes Airbnb jobs, parses HTML, and outputs new postings.
- **amd/amd_jobs.py**: Fetches AMD jobs in Washington and eligible remote locations.
- **apple/apple_jobs.py**: Fetches Apple software engineering search results for Washington and eligible U.S. home-office roles.
- **atlassian/atlassian_jobs.py**: Fetches Atlassian engineering roles in Washington and eligible remote locations.
- **crowdstrike/crowdstrike_jobs.py**: Fetches CrowdStrike jobs, deduplicates, and outputs new postings.
- **nvidia/nvidia_jobs.py**: Fetches Nvidia jobs, deduplicates, and outputs new postings.

Each script:
- Fetches jobs from the company's API or web endpoint
- Deduplicates against previously seen jobs (using a local JSON file)
- Outputs new jobs to a results text file (used by the main script)

## Customization
- To add more companies, create a new script following the pattern above and add it to the `SCRIPTS` list in `generate_html.py`.
- To change the HTML/CSS, edit `templates/jobhunt_template.html` and `static/style.css`.

## Directory Structure
```
project_root/
├── src/
│   ├── airbnb/
│   │   └── airbnb_jobs.py
│   ├── amd/
│   │   └── amd_jobs.py
│   ├── apple/
│   │   └── apple_jobs.py
│   ├── atlassian/
│   │   └── atlassian_jobs.py
│   ├── crowdstrike/
│   │   └── crowdstrike_jobs.py
│   ├── intel/
│   │   └── intel_folsom_jobs.py
│   ├── nvidia/
│   │   └── nvidia_jobs.py
│   ├── oracle/
│   │   └── oracle_jobs.py
│   └── (shared modules, if any)
├── output/
│   ├── jobhunt_results.html  # The latest HTML report
│   └── archives/            # Archived previous reports
├── static/
│   └── style.css
├── templates/
│   └── jobhunt_template.html
├── generate_html.py
├── requirements.txt
└── README.md
```

## Notes
- Make sure all scripts have the necessary permissions to write to their output files.
- If you add new scripts, ensure their output format matches the expected `Job Title : Job Link` format for best HTML rendering.
- The project is designed for extensibility and easy maintenance.

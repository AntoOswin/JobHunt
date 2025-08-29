# Job Hunt Automation Project

## Project Intent
This project automates the process of collecting, filtering, and presenting job postings from multiple major tech companies. It is designed to help job seekers quickly view and compare new job opportunities from various sources in a single, styled HTML report.

## How It Works
- Each company has a dedicated Python script that fetches job postings from their respective career APIs or web endpoints.
- The main script, `generate_html.py`, runs all these job scripts, collects their results, and generates a unified HTML report.
- The HTML report is styled and archived automatically, so you always have a history of previous results.

## Usage
1. **Install Requirements**
   - Make sure you have Python 3.x installed.
   - Install required packages using the provided `requirements.txt` file:
     ```bash
     pip install -r requirements.txt
     ```
2. **Run the Main Script**
   - From the project root, run:
     ```bash
     python generate_html.py
     ```
   - This will:
     - Run all job-fetching scripts
     - Collect their output
     - Archive the previous HTML report (if any) to `output/archives/`
     - Generate a new HTML report at `output/jobhunt_results.html`

3. **View and Use Results**
   - Open `output/jobhunt_results.html` in your web browser to see the latest job postings, categorized by company in a sortable, styled table.
   - You can click on any job link to open the job posting in a new browser tab.
   - Previous reports are archived in `output/archives/` with a timestamp, so you can review past job search results at any time.
   - You may share the generated HTML file with others or upload it to a web server for remote access.

## Script Overview

### Main Orchestration
- **generate_html.py**
  - Runs all job scripts
  - Reads their output files
  - Generates a styled HTML report using a template and CSS
  - Archives previous reports

### Company Job Scripts
- **oracle/oracle_jobs.py**: Fetches and classifies Oracle job postings, including hybrid/in-person filtering.
- **intel/intel_folsom_jobs.py**: Fetches Intel Folsom jobs, deduplicates, and outputs new postings.
- **airbnb/airbnb_jobs.py**: Scrapes Airbnb jobs, parses HTML, and outputs new postings.
- **amd/amd_jobs.py**: Fetches AMD jobs for Folsom, deduplicates, and outputs new postings.
- **apple/apple_jobs_sacramento.py**: Fetches Apple Sacramento jobs, deduplicates, and outputs new postings.
- **atlassian/atlassian_jobs.py**: Fetches Atlassian jobs, filters for remote US software engineering roles, and outputs new postings.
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
│   │   └── apple_jobs_sacramento.py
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

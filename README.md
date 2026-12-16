# JobHunt

JobHunt searches employer career sites for engineering and related technical roles, removes postings already reported and builds a local HTML report with direct job links. It supports independent searches for Washington and California, including eligible U.S. remote roles. Oracle is searched nationwide.

## Quick start

Use Python 3.10 or later with a virtual environment. From the repository root, run these commands in PowerShell.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe generate_html.py
```

On macOS or Linux, use `.venv/bin/python` in place of `.\.venv\Scripts\python.exe`. The examples below use `python` from an activated environment.

**Upgrading from JSON history?** [Import the existing records](docs/specs/06-runbook-release-plan.md#import-legacy-history) before the first search to avoid seeing previous postings again.

## Choose a search

| Search | Command | Settings | Report |
| --- | --- | --- | --- |
| Washington | `python generate_html.py` | [washington.json](config/washington.json) | `output/jobhunt_results.html` |
| California | `python generate_html.py --profile california` | [california.json](config/california.json) | `output/california/jobhunt_results.html` |

In PyCharm, use **generate_html.py** as the script and the repository root as the working directory. Set **Parameters** to `--profile california` for California. Enable terminal emulation for an in-place progress bar.

```shell
python generate_html.py --only microsoft,google
python generate_html.py --exclude deloitte --no-browser
python generate_html.py --profile california --all-current --verbose
```

- **--only** selects the listed employer keys, even if disabled. **--exclude** removes keys from that selection for one run.
- **--all-current** includes previously seen matches. Both views update history after the report is saved. An employer with no displayed matches appears in the yellow section. Failed searches appear separately in red.
- **--no-browser** skips opening Chrome. **--verbose** shows individual durations and diagnostics.

A limited search also replaces the active report. The previous file is archived. For a live preview of one board without changing any report or history, run `python -m src.collectors oracle`. It prints JSON. Add `--profile california` to preview the California search.

## Configure employers and runtime

Each profile lists every employer key under `companies`. Set the value to `true` or `false`. To keep preferences local, create `config/washington.local.json` or `config/california.local.json`. Include only values to override. Edit the existing file if it is already present.

```json
{
  "companies": {
    "microsoft": true,
    "deloitte": false
  },
  "max_workers": 8,
  "open_browser": true,
  "chrome_profile": "Profile 1"
}
```

| Setting | Default | Meaning |
| --- | --- | --- |
| `max_workers` | 8 | Maximum employer processes running at once, from 1 to 64 |
| `timeout_seconds` | 120 | Time limit per attempt, from 1 to 3,600 seconds |
| `max_attempts` | 3 | Total attempts for retryable errors, from 1 to 10 |
| `backup_count` | 7 | Local database snapshots retained per profile, from 1 to 100 |
| `open_browser` | true | Open the saved report in Chrome |
| `chrome_profile` | Empty | Chrome folder name from the end of **Profile Path** at `chrome://version`. An empty value uses `JOBHUNT_CHROME_PROFILE` when set, then Chrome’s normal selection. |

## How it works

The [registry](src/collectors.py) connects employers to shared Workday, Greenhouse and Ashby providers and [custom adapters](src/adapters). The [runner](src/runner.py) starts searches with longer observed durations first. The [report](src/report.py) keeps the registry’s reading order. Separate [SQLite databases](src/database.py) store first-seen IDs and timing estimates.

A successful search means the provider returned usable data. Employer feeds can omit secondary offices, change their markup or leave residency restrictions in the full posting. Confirm eligibility on the employer’s site. A seen job is a reported opening, regardless of whether someone opened it or applied.

## Documentation

- [Business case](docs/specs/01-business-one-pager.md) and [product requirements](docs/specs/02-product-requirements.md)
- [Report design](docs/specs/03-design-ux.md) and [technical design](docs/specs/04-technical-rfc.md)
- [Acceptance tests](docs/specs/05-acceptance-test-plan.md) and [operations, backups and releases](docs/specs/06-runbook-release-plan.md)
- [Learning Mode for all four helpers](docs/learning-mode.md)
- [Greenhouse and Candidate helpers, installation and reusable answer examples](docs/form-helpers.md)
- [Workday Apply Helper setup guide](docs/workday-apply-helper.md) and [extension specification](docs/specs/08-workday-application-assistant.md)
- [Optional Oracle Apply Helper](docs/oracle-apply-helper.md) and [extension specification](docs/specs/07-oracle-application-assistant.md)

## Privacy

Reports, databases, backups and local overrides stay on the machine and are ignored by Git. Back up the data directory privately. Review earlier commits and other branches for historical data before distributing any existing repository.

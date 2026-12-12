# 6. Runbook and release plan

## For every change

1. Update the relevant spec and acceptance case first. Small changes can update only the affected sections.
2. Implement against the agreed behavior. Use fixtures for regression coverage and inspect live providers from isolated state for collector changes.
3. Record verification and any behavior change before merging. Shared changes must pass the checks for both profiles.

## Add or repair an employer

- Check the employer’s live careers site for relevant roles and eligible locations. Inspect multiple pages or location facets if the site uses them.
- Reuse a shared provider adapter where possible. Capture a minimal fixture that exercises location fields, pagination, and any failure involved in the change.
- Run the affected collector against live data in an isolated checkout. Verify a posting link, its reported location, and the selected profile’s employer settings before enabling it.

## Run JobHunt today

Open the **JobHunt (PyCharm)** shortcut, select **Generate JobHunt Report**, and run it from the Washington checkout. The same commands work from that checkout’s PowerShell terminal.

```powershell
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -m unittest discover -s tests -v
.\venv\Scripts\python.exe generate_html.py
```

On the shared laptop, **Generate JobHunt Report** uses the verified interpreter at `venv/report-runtime/Scripts/python.exe`. PyCharm uses the project interpreter for other configurations. The Washington report is at `output/jobhunt_results.html`. The last command runs a real search and updates seen history. Add `--all-current` to include previously seen open jobs. Set `JOBHUNT_CHROME_PROFILE` to the folder name shown under **Profile Path** on Chrome’s `chrome://version` page. Run the legacy California search from a separate checkout of `main` if it’s needed before cutover.

For a single board, use `python -m src.collectors oracle --state-dir output/check-oracle` from the repository root. Use a separate directory for diagnostics. Without `--state-dir`, that command updates the regular Oracle history. For the full report, `--verbose` includes individual collector logs and `--no-browser` suppresses the Chrome launch. Neither option isolates history.

## Roll out the shared-profile release

| Stage | Action and verification |
| --- | --- |
| 1. Back up | Make the copy between runs so all history files reflect completed runs. Verify both branch tips on the private remote. Copy Vikram’s live collector state, Anto’s latest legacy histories, and any archived reports the users want to keep to an approved private backup location. Record the source paths and copy time. |
| 2. Build and rehearse | Implement on a branch from the Washington code. Run the [acceptance checks](05-acceptance-test-plan.md). Import copies into a disposable checkout, compare each employer’s seen-ID set and sample dates, and restore both backups before touching live state. |
| 3. Cut over | Preserve named references to both pre-cutover tips, then land the shared runner on `main` without rewriting existing history. Import the verified copies into separate profile directories. Configure the two PyCharm entries and confirm their working directory is the repo root. |
| 4. Verify | With copied state, run `generate_html.py --profile vikram --no-browser` and the corresponding Anto command. Verify filters, paths, counts and error handling. Then confirm each production launch uses its own Chrome profile. Keep the original checkout and backup until both production configurations have passed verification. |

## Troubleshooting and rollback

| Symptom | Action |
| --- | --- |
| Report lists an errored employer | Read its console error. Check the live career page and adapter response. Confirm pagination and filters before changing them. |
| Several employers fail with HTTP 429 or 403 | Use the error details to distinguish throttling (429) from a refused request (403). Compare a reproducible failure with the last working interpreter in an isolated checkout if the failures started after a Python update. |
| Zero new jobs after a successful run | Use all-current to see currently open matches, including seen ones. Check the selected search and its location rules if the list looks wrong. |
| Chrome does not open, or opens the wrong account | Check the run configuration and Chrome profile folder. The console gives the path to the saved HTML. |
| History missing, corrupt, or written to the wrong profile | Stop runs for that profile. Copy the affected state for diagnosis. Restore only that profile from its verified backup and validate using an isolated run. |
| Shared release fails a cutover check | Pause new-profile runs and use the corresponding pre-cutover checkout with its legacy state. Preserve all post-cutover history separately and reconcile it by profile before retrying. |

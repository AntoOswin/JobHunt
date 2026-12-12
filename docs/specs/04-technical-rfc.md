# 4. Technical specification and RFC

**Status** — Proposed. The current baseline is `main` at `dbbce5d` and `vikram/washington` at `ba92be5`.

## Decision

Use the Washington branch’s registry and shared provider adapters as the starting point. Move geography and employer choices into two named profiles. Keep provider code shared and keep mutable data outside the source tree. This lets one collector fix serve both profiles.

| Component | Contract |
| --- | --- |
| Entry point | `generate_html.py --profile {anto,vikram} [--all-current] [--no-browser]`. Omitting `--profile` selects Vikram during the rollout. Reject unknown profiles or an empty employer configuration before fetching or writing. |
| Profile configuration | A checked-in Python mapping holds the profile ID, display name, eligible state, enabled collector keys, and explicit employer exceptions. Set the local Chrome folder name per PyCharm configuration using `JOBHUNT_CHROME_PROFILE`. |
| Registry and adapters | Reuse [collectors.py](../../src/collectors.py) and the Workday, Greenhouse, and Ashby adapters in [engineering_jobs.py](../../src/engineering_jobs.py). Each adapter yields the common [Job](../../src/job_postings.py) shape with ID, title, URL, locations, and available legacy IDs or verified scope. Use one module command, `python -m src.collectors <key>`, for individual boards. Keep company-specific modules in `src/adapters/` and use the same registry, filters and state filenames as the full report. Keep historical California snapshots on `main`. For HubSpot, match feed job IDs to the English job sitemap’s detail URLs. |
| Search policy | Pass the same profile to provider queries and final filtering. Match any eligible office. For remote roles, require evidence of U.S. eligibility and apply explicit state restrictions. Evaluate documented exceptions by profile and employer. Keep shared role rules and use provider details when a listing summary is ambiguous. Reuse live location facets where reliable. If the available facets cover only part of the search, fetch broadly and apply the same final profile filter to all pages. |
| Output and history | `output/<profile>/jobhunt_results.html`, `output/<profile>/archives/`, and `output/<profile>/collectors/<company>/`. Keep existing collector filenames where practical to simplify imports. Treat seen IDs as strings keyed by profile and employer. |

## Run and failure handling

1. Resolve the profile and state paths, then acquire a per-profile lock. A second run for the same profile exits with a useful message. Different profiles can run independently.
2. Fetch live results with up to eight concurrent collectors and a timeout per attempt. Use backoff between attempts. Workday’s read-only search POSTs may retry transient HTTP errors and must honor any server retry delay within the collector timeout. A successful empty response stays distinct from parsing, network, and timeout failures. Warn about requisition-only rows with no title or link and count those rows when advancing through a page.
3. Filter, deduplicate against current and legacy IDs, and stage the report and successful history updates. Use results produced by this run.
4. Archive the previous report and publish the new HTML atomically before committing successful employers’ history files one at a time. An interruption may re-show some jobs on the next run. It must never mark a job seen before its report is saved.
5. Print a run summary and open Chrome if requested. A launch error keeps the report usable. `--no-browser` skips only the browser launch, so use isolated state for test runs.

## Migration and compatibility

- Copy only Vikram’s live state from `output/washington/collectors/` into `output/vikram/collectors/`. Import Anto’s latest available California histories into `output/anto/collectors/` from the California checkout or the committed `main` snapshots.
- Use an explicit employer and filename mapping. Support legacy JSON lists and objects. Preserve existing seen dates and use provider ID aliases where known. Verify a second import leaves the same records.
- Keep the old branches and source histories available through cutover. Keep reports and mutable history Git-ignored. Use the [runbook](06-runbook-release-plan.md) for rollout and recovery.

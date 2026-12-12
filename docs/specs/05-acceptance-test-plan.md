# 5. Acceptance criteria and test plan

**Status** — Release criteria for the proposed shared-profile implementation

## Acceptance checks

| Requirement | Test | Pass condition |
| --- | --- | --- |
| JH-01 | Run both profiles from the same checkout. Run without a profile, with an invalid name, and with zero enabled employers. | The selected profile appears in the console and in the report. No-argument mode selects Vikram during migration. An invalid name or empty configuration exits before a network call or write. |
| JH-02 | Use postings for Seattle, Bellevue, other Washington cities, California, Washington DC, India, and a California/Seattle multi-office posting. Test verified U.S. remote, California-only remote, Washington-only remote, and bare “Remote”. Test a remote listing with a required office in India and Oracle’s exception. | Each profile accepts its own eligible offices and remote roles. The multi-office posting is eligible in both. Washington DC and India alone are excluded. Bare “Remote” without further evidence is excluded. The nationwide exception appears with a scope label. |
| JH-03 | Test software, SRE, cloud, data, security, and adjacent titles across levels. Test unrelated roles and a disabled employer. | Relevant titles remain visible, unrelated roles are excluded, and a disabled employer is neither fetched nor counted. |
| JH-04 | Feed the same job twice, then repeat the run with default and all-current modes. Include a known legacy ID. | The default first run shows one row, the repeat default omits it, and all-current shows it once. A job already seen under a legacy ID stays seen. |
| JH-05 | Simulate five enabled employers with two job tables, one failure, and two empty results. Also test all jobs, all empty, and all errors. | Job tables come first, then **Errored out (1/5)** and **No new jobs found (2/5)**. Every employer appears exactly once. Empty summary tables are absent. |
| JH-06 | Launch each named run configuration with Chrome on the shared laptop. Open a posting, then test an unavailable Chrome profile. | The correct profile opens the HTML and uses the same account in the job tab. On failure, the console identifies the saved HTML path. |
| JH-07 | Migrate copies of both histories twice, run both against one shared eligible posting, and restore each backup in an isolated checkout. | Mapped IDs and existing timestamps agree with the sources. Running a profile changes only its own output and history. Either profile can be restored on its own. |
| JH-08 | Simulate a successful empty board, a timeout or malformed response, a failed report write, and a second run of the same profile. | Failed or stale output never appears as current jobs. Other boards keep working. A failed report write leaves seen history unchanged. The concurrent same-profile run exits cleanly. |

## Collector regression checks

- Resolve every registered adapter. Compare enabled keys, state paths and filenames before and after a layout change. Test the single-board command against isolated state and preserve legacy IDs.
- Exercise simultaneous workers, queued jobs, retries, the final worker, a narrow console and redirected logs. Verify summary totals and jump links with mixed results and empty sections.

- When Oracle or Workday returns a known maintenance page, or Deloitte asks to try again later, mark the board unavailable in the error table, skip immediate retries, and keep its seen-job history. Verify that the progress bar names the last outstanding board and the console records its duration.

- Check that Amperity report links open the named posting and its application. For Vercel, require a listed Washington location or explicit U.S. remote eligibility. Exclude hybrid roles that mention remote work without confirming the eligible geography.

- An advertised U.S. remote role must respect mandatory state, region, and time-zone residence requirements in the posting. A preference or required working hours alone does not restrict residence. A home-office flag with only an out-of-state Apple city does not establish eligibility.

- Deloitte and UKG expansion: check a Washington posting from each board and its direct job link. Verify secondary offices and nationwide U.S. remote evidence. Exclude U.S.-based hybrid postings without a Washington office.

- Employer expansion: verify all 12 added boards are enabled in the shared runner. Check a Washington or U.S. remote role and a direct posting URL for each employer. Confirm overseas, other-state office-only, and Washington-excluded remote listings stay out. Use ByteDance’s Experienced category to exclude its campus posts.

- Join HubSpot feed IDs to the English sitemap and verify the chosen link opens the posting by ID. If the sitemap is missing one ID, use HubSpot’s detail route for that ID.

- Feed Workday a page of valid jobs and a bare requisition ID, followed by a second page. Valid jobs appear, the incomplete row is reported, and the next offset counts all rows the provider returned.
- Verify that a transient Workday search POST can retry, a provider’s retry delay is respected, and the runner keeps its concurrency and attempt limits.

## Execution and release gate

- Run `python -m unittest discover -s tests -v` and `python -m pip check` with the project interpreter. Keep deterministic fixtures for provider formats, location edge cases, and failure paths.
- Use a disposable checkout or copied state for migration tests and live smoke checks. Inspect a Washington job, a California job, an eligible remote job, and a deliberately failed board. A live site can have no qualifying openings on the day. Use fixtures to exercise those positive cases.
- Record each check’s result, commit, and any provider issue. Release when all required checks pass and a backup restore has been verified for both profiles.

See the [runbook and release plan](06-runbook-release-plan.md) for the rollout sequence.

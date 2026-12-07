# 2. Product requirements

**Status** — Proposed for the first shared-profile release

## Current behavior

Anto’s `main` branch runs the original California collectors and has committed per-company history snapshots. Vikram’s branch uses a shared collector registry, opens the report in Chrome, and saves live seen jobs under `output/washington/collectors/`. Both branches are backed up in the private GitHub repository. The live Washington history needs its own backup.

## Requirements

| ID | Requirement |
| --- | --- |
| JH-01 | **Choose a search.** Provide named `anto` and `vikram` profiles. Each profile has its own employer selection, geography, report, and browser setting. Keep Vikram’s current no-argument command working during migration. Show the active search on the report and in the console. |
| JH-02 | **Match geography.** Anto gets California and remote roles eligible from California. Vikram gets Washington state, including the Seattle area, and remote roles eligible from Washington. Check every listed office and any clear location restrictions in the posting. Bare “Remote” needs geographic evidence. Preserve Oracle’s nationwide exception and make it visible in results. |
| JH-03 | **Keep engineering coverage broad.** Include software, platform, cloud, infrastructure, reliability, data, security, and adjacent technical roles across experience levels. Keep the existing exclusions for clearly unrelated disciplines and internship or graduate programs. Carry forward each search’s employer choices. Vikram’s profile keeps Microsoft disabled. |
| JH-04 | **Show new or all current matches.** The default view shows postings first seen by that profile. An all-current view includes still-open matches already seen. Both views record matching jobs as seen. Duplicate listings and supported legacy IDs resolve to one occurrence per employer. |
| JH-05 | **Make results scannable.** Show employer tables only when they contain displayed jobs. Below them, show `Errored out (N/T)` before `No new jobs found (N/T)`. Count enabled employers in `T`, display each in exactly one group, and omit empty status tables. |
| JH-06 | **Open the right browser profile.** Open the HTML automatically in the selected user’s Chrome profile. Keep the saved HTML available when Chrome or the profile cannot be used. Job links open in a separate tab for manual applications. |
| JH-07 | **Preserve independent history.** Carry forward existing records without mixing users, keep prior reports per profile, and document private backup and recovery for both code and runtime history. |
| JH-08 | **Handle partial failures.** Continue after a board fails. Distinguish a confirmed empty result from a failed or unreadable response. Keep an actionable console message for each failure and use live career-site data for every run. |

## Scope decisions

Use the selected profile’s existing employer set as the starting point. Add or re-enable a board after verifying that it carries relevant roles and that the adapter can verify locations. A board may stay enabled through a stretch with few openings. A separate employer expansion is outside this release.

See the [UX spec](03-design-ux.md) for the report behavior and the [test plan](05-acceptance-test-plan.md) for release checks.

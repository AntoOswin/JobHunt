# 1. Business requirements and one-pager

**Release proposal** — Shared JobHunt with separate Anto and Vikram searches

## Problem

Anto and Vikram use the same laptop to look for jobs in different regions. JobHunt currently keeps Anto’s California search on `main` and Vikram’s Washington search on `vikram/washington`. Maintaining two versions of the application makes it harder to share collector fixes. Combining their job histories would also cause one person’s run to hide listings from the other person.

## Goal

Keep one application for collecting jobs and generating HTML reports. Anto and Vikram each select a search profile with its own locations, employer settings, Chrome profile, and seen-job history.

| User | What they need |
| --- | --- |
| Anto | Resume a California and eligible U.S. remote search using his existing job history. |
| Vikram | Find software engineering and related technical roles in Washington and eligible U.S. remote roles, then review and apply in his Chrome profile. |
| Maintainer | Fix a collector once, verify it against both profiles, and recover either search independently. |

## Release scope

- One supported runner and one report format for both profiles.
- Preserve the two Git branch histories and migrate each person’s own seen-job records.
- Collect from employer career sites, filter and deduplicate results, and open the local report in Chrome for manual applications.
- Leave account sign-in, applications, and scheduling to the user. A hosted dashboard and automated applications are outside this release.

## How we’ll know it works

- Both profiles can run from the same checkout and open the correct report in the chosen Chrome profile.
- A job eligible for both searches can appear independently in each profile’s new-results report.
- Sampled previously seen jobs remain seen after migration. Each history can be restored independently from backup.
- One failed employer leaves the other results usable and appears in the report’s error table.

See the [product requirements](02-product-requirements.md) for the individual release requirements and the [test plan](05-acceptance-test-plan.md) for how to verify them.

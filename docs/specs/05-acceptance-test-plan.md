# Acceptance and release tests

| Coverage | Check | Expected result |
| --- | --- | --- |
| JH-01, JH-03 | Load both profiles and temporary filters. Try unknown keys, invalid limits and an empty selection. | Only the intended boards run. Invalid settings stop before network activity. |
| JH-02 | Test in-state, out-of-state, multiple offices, Washington DC, Canada, bare remote roles, restricted remote roles and Oracle. | Each region accepts eligible roles and rejects incompatible locations. |
| JH-04 | Repeat a result, use an old ID, change profiles and request all matches. | A repeated job appears only on request. An alias retains the original date. |
| JH-05, JH-06 | Render mixed, failed and empty searches with and without browser launch. | Every employer is counted once. Links and headings match the selected profile. |
| JH-07 | Import each source twice and restore a snapshot to a separate directory. | Compare every employer, ID and date. Verify backup retention and database integrity. |
| JH-08 | Interrupt publication, contend for a lock, simulate maintenance and record a slow employer. | No unpublished job becomes seen. Same-profile runs are refused. Other profiles remain independent. Slow boards start early. |

## Provider checks

Exercise pagination, secondary offices, malformed pages, canonical job URLs, regional exclusions and retry limits. Include Workday maintenance, Deloitte detail checks, Apple home-office restrictions, Vercel hybrid roles and HubSpot links.

Verify both Stripe index formats preserve posting IDs, secondary offices and direct URLs. A missing index must fail visibly. For Google, simulate a transient page failure, confirm the retry keeps earlier pages and verify persistent failures identify the affected page.

Run the unit suite and dependency checks in the [runbook](06-runbook-release-plan.md). For live checks use disposable copies of the histories. Compare the rendered employer count with the selection and review provider errors independently of test failures.

## Employer feed changes

- Check Airbnb's posting text for U.S. remote eligibility and required offices. A San Francisco office alone must never qualify for Washington.
- Check Stripe's paginated location results, repeated pages, secondary offices and job ID deduplication.
- Verify a connection timeout at AMD leaves history untouched and avoids repeated full search attempts.
- Validate new employers against live regional openings and direct job links. Preserve the California selection.

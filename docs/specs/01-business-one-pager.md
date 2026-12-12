# JobHunt · Business case

## Problem

Checking dozens of career sites by hand takes time. Many listings repeat across searches, and a remote label can hide a residency restriction. A failed search can also look like a day with no openings.

## Outcome

Give each job seeker a local report of new engineering openings with direct application links. Keep each search independent, including its geography, employers, browser preferences and seen history. Let readers distinguish employers with no new matches from those that could not be checked.

## Measures of success

- Every selected employer appears exactly once in the report.
- A repeat search suppresses previously reported postings. A failed publication never hides new postings.
- A backup restores the same employer IDs, job IDs and first-seen dates.
- A slow employer can run alongside other searches without changing the reading order.

The project runs on one computer. Hosted accounts, a database server, automatic job recommendations and tracking application outcomes are outside the report's scope. The optional Oracle browser extension operates separately.

[Product requirements](02-product-requirements.md)

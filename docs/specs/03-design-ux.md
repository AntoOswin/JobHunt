# 3. Design and UX specification

**Covers** — JH-01, JH-04, JH-05, JH-06, JH-08

## Run and review

1. In PyCharm, choose **JobHunt — Anto (California)** or **JobHunt — Vikram (Washington)**. The run console names the selected search and shows progress.
2. The runner saves the report and opens it in that search’s Chrome profile. Its heading identifies the search, and one line shows the run time and whether it displays new or all current matches.
3. Review openings under each employer and open job links in a new tab. Apply on the employer’s site using the selected Chrome account.

The command line offers the same profile choices. If automatic opening fails, the console gives the exact saved file path and explains whether Chrome or its configured profile could be found.

## Washington console and report

- Show completed employers, total, and percentage on one line. Name the most recently started active employer and others that fit, then give the remaining active count. Queued and completed employers are excluded. When one remains, show its name until completion.
- Print retries and errors above the bar. Redirected logs use ordinary lines. Keep full diagnostics available with `--verbose`.
- Show the run mode, time, job and employer counts, and links to populated status sections above the tables. Keep the two job columns and status order on small screens.

## Report layout

| Order | Section | Display |
| --- | --- | --- |
| 1 | Employers with displayed jobs | Employer heading followed by the original two-column **Job Title** and **Job Link** table with green column headers. Use the configured employer order. Show a verified scope label for nationwide exceptions, where applicable. |
| 2 | Errors | Red heading such as **Errored out (2/53)**. List failed and timed-out employers. Show the table when at least one employer failed. |
| 3 | Empty results | Yellow heading with black text, such as **No new jobs found (30/53)**. List employers that completed successfully and produced zero rows for the selected run mode. Show the table when at least one employer qualifies. |

The denominator is the number of enabled employers for that run, so it changes with the selected profile and employer settings. A board with only seen matches can be listed under **No new jobs found** in the default view and show job rows in the all-current view.

## Readability and failure states

- Use real table headers, readable contrast, visible keyboard focus, and wrapping for long job links.
- Keep successful job links usable even when some employers fail. The console gives error details and the report lists the affected employers.
- When every board succeeds and produces zero new rows, the yellow table shows the entire result. When every board fails, the red table makes the failure clear.

See the [product requirements](02-product-requirements.md) for search eligibility rules.

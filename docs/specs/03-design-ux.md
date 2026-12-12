# Report and console design

## During a search

Identify the search region and concurrency limit in the console. In interactive terminals, show one progress bar with completed and total employers, percentage and active names. Use **+N** when additional searches are running. Show elapsed time for the final employer. Use ordinary lines for redirected output. Keep retries and failures visible.

## Reading the report

The header shows the search region, remote scope, any nationwide exception, run time, view, posting count and successful employer count. Jump links point to populated status sections.

| Order | Section | Presentation |
| --- | --- | --- |
| 1 | Employers with matches | Green headers for job title and direct link. Preserve registry order regardless of completion time. |
| 2 | Errored out | Red header with failed and total counts. Distinguish recognized maintenance outages. |
| 3 | No new jobs found | Yellow header with black text and empty and total counts. |

Long URLs wrap on small screens. Keyboard focus remains visible. Job links open in a new tab. Previously published reports remain available in the selected profile's archive.

[Technical design](04-technical-rfc.md)

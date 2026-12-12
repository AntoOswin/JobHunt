# Technical design

## Process boundaries

The command validates the profile and employer selection before starting workers. One OS file lock protects each profile through import, backup, collection and publication. Process exit releases the lock. Separate profiles have independent locks, databases and report directories.

The runner uses bounded threads to supervise isolated collector subprocesses. Each receives the selected state and a single employer key. Workers query live providers, apply role and geography rules and return structured results. They never write to the history database. A failed worker contributes an error status and no postings.

## Storage and consistency

SQLite runs locally through Python's standard library. Each profile has a separate database. The seen table uses employer and posting ID as a composite key. Preserve the original first-seen date when importing or resolving a legacy alias. Record successful durations to schedule long searches early while preserving report order.

Before updating a database, take a consistent local snapshot. Stage history in one transaction. Render the HTML, archive the previous report and atomically replace the destination before committing. A failure before replacement rolls back the transaction. A crash after replacement and before commit can repeat a job on the next run. This is preferable to hiding an unpublished job.

## Compatibility

The importer accepts legacy dictionaries, ID lists and the separate Microsoft text lists. Repeated imports leave existing dates intact. Use explicit regional sources and keep the old files available for rollback. Never use previously fetched responses as live search results.

[Acceptance tests](05-acceptance-test-plan.md)

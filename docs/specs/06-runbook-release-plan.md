# Operations and release guide

## Routine use

Follow the [quick start](../../README.md#quick-start). Use the same interpreter for installation, execution and tests. The default profile is Washington. The California profile uses a separate report, archive, lock, database and backup directory.

| Artifact | Washington | California |
| --- | --- | --- |
| Database | `data/washington.db` | `data/california.db` |
| Snapshots | `data/backups/washington/` | `data/backups/california/` |
| Report | `output/jobhunt_results.html` | `output/california/jobhunt_results.html` |
| Archive | `output/archives/` | `output/california/archives/` |

## Import legacy history

1. Stop the old runner. Make a private copy of the original company folders. Keep that copy until the migrated history and a restored snapshot have been verified.
2. Choose the folder containing the company subdirectories for exactly one search. Use the Washington collector directory or an exported California source tree. The importer cannot infer a person's identity from job IDs.
3. Run the appropriate command. Replace `legacy-california/src` with the path to the California export.

```shell
python -m src.migrate --profile washington --source output/washington/collectors
python -m src.migrate --profile california --source legacy-california/src
```

The importer accepts registered JSON history filenames and Microsoft ID lists. It preserves first-seen dates where provided, leaves missing dates unknown and ignores IDs already stored. Repeating an unchanged import should add zero records. Compare the reported count with the source’s distinct employer and ID pairs, including disabled employers. Old JSON files are retained and no longer updated.

## Back up and restore

Each run takes a snapshot of the prior database before collection. A successful import also creates a snapshot. The default retention is seven snapshots per profile. Copy the data directory to separate private storage between runs for protection against device loss. Local snapshots share the same disk as the active database.

To restore, close any running search for the profile. Move the current database and any matching journal, WAL and SHM files together to a private recovery folder. Select a snapshot by its UTC timestamp. Substitute the actual filename in this example.

```shell
python -m src.migrate --profile washington --restore data/backups/washington/history-TIMESTAMP.db
```

The restore command checks integrity and profile identity and refuses to overwrite a database. Compare the restored record count with the snapshot. A rollback can cause newer postings to appear again. Restoring a database leaves the report archive unchanged.

## Troubleshooting

| Symptom | Action |
| --- | --- |
| Profile locked | Check for an active run. The OS releases the lock when the process exits. A remaining lock file is normal. |
| Employer in the red table | Use `--only KEY --verbose` for details or `python -m src.collectors KEY` for a Washington preview. A recognized maintenance response skips immediate retries. |
| Missing job | Check the profile, employer switch and residency rules. Use `--all-current` to include seen matches. |
| Publication failed | Check file permissions and available space. Run again once repaired. Previously unpublished postings remain eligible. |
| Browser did not open | Open the report directly and check the Chrome installation and selected profile folder. |

## Change and release checklist

1. Update the affected requirements and acceptance cases. Register new boards in `src/collectors.py` and add a switch in both profile files. Prefer an existing provider. A custom adapter exposes `collect_jobs()` and yields [Job records](../../src/job_postings.py).
2. Run the following checks from the repository root.

   ```shell
   python -m pip check
   python -m unittest discover -s tests -v
   git diff --check
   ```

3. In a disposable copy, rehearse both imports and restores. Run each profile with `--no-browser`, then inspect the saved reports. That flag alone does not isolate history. Confirm the total employer counts, links, remote rules and failure handling.
4. Review the staged paths for private data. Record the revision and verification results. Keep the previous revision and a pre-release snapshot until both searches pass.
5. If rollback is necessary, restore the earlier code in a separate checkout. Use matching copies of its state. A legacy JSON runner cannot read newer SQLite history.

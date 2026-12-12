# Product requirements

| ID | Requirement |
| --- | --- |
| JH-01 | Default to Washington. Support a separate California search from the same installation. Reject unknown profiles, unknown employer keys and empty selections before contacting employers. |
| JH-02 | Include in-state openings and eligible U.S. remote work. Consider secondary offices and explicit residency restrictions where supplied. Bare remote labels alone are insufficient. Label Oracle's nationwide exception. |
| JH-03 | Cover engineering and adjacent technical roles across experience levels. Keep employer availability separate from user preferences. Allow temporary includes and exclusions without changing saved choices. |
| JH-04 | Identify a posting by profile, employer and job ID. Honor supported legacy aliases. Show new matches by default and all live matches on request. Both views update history after publication. |
| JH-05 | Keep the configured reading order. Count successful empty and failed employers separately. Omit empty status sections. |
| JH-06 | Open the saved report in Chrome unless disabled. A launch failure must leave a readable file. |
| JH-07 | Preserve imported history and dates, including disabled employers. Maintain independent local backups with bounded retention. Never publish runtime data to source control. |
| JH-08 | Isolate site failures and reject overlapping runs of one profile. Allow different profiles to run concurrently. Start historically slow searches early. |

[Interface](03-design-ux.md) · [Acceptance tests](05-acceptance-test-plan.md)

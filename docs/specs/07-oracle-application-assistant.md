# Oracle Apply Helper specification

The optional Chrome extension assists with Oracle Careers applications. It runs separately from the report generator. Installing or running JobHunt does not install the extension or submit applications.

## Workflow

| Stage | Expected behavior |
| --- | --- |
| Start | Start from a selected Oracle requisition. Validate the origin, path and job before acting. Keep each tab's progress separate. In toolbar and Auto mode, click OK only on the recognized Before you apply dialog. |
| Email | Use the saved email. Automatic acceptance of terms and code requests require a separate opt-in. Stop on a conflicting email. |
| Verification | The applicant enters the code on Oracle’s page. Resume when the verified application appears. |
| Contact details | Check visible fields. Pause for missing required values or validation errors. |
| Education and experience | Wait for saved records to load. An empty add button does not count as a saved entry. |
| Questions | Use configured voluntary answers and preserve existing selections. Set the earliest available date to 15 calendar days ahead when the field exists. Flag unanswered required questions. |
| Signature | Leave signing and submission to the applicant by default. Automatic signing requires explicit configuration, a saved full name, completed fields and an enabled submit button. |

The extension stores preferences in the selected Chrome profile. Verification codes stay with the applicant. Limit automatic submission attempts to one per requisition per Chrome session. A click is not proof of submission. Check Oracle’s confirmation or application history.

Section 3 follows the form order. Apply the date and approved questions before the diversity, veteran and optional disability controls. Confirm Gender using the selected value or the filled row and clear control after selecting the exact option. A rejected selection, a conflicting disability answer or an unfamiliar notice must stop automatic signing. The optional local applicant file supplies only an unset disability preference for the matching saved full name. Never commit this file.

## Verification

Follow the [illustrated setup guide](../oracle-apply-helper.md). Test the extension separately using a disposable browser profile and synthetic applicant data.

```shell
python -m pip install playwright
python -m playwright install chromium
python tests/oracle_apply_helper_smoke.py
```

Verify manual and automatic preparation, consent settings, a verification reload, slow profile records, date boundaries, missing fields, conflicting emails and duplicate submission prevention. Keep live application checks separate from automated release tests. Never use a real application to test submission behavior.

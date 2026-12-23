# Learning Mode

Learning Mode remembers answers you enter. Auto mode fills forms. You can turn either one on independently.

## Get started

1. Use your own Chrome profile. On a fresh checkout, run `python tools/build_form_helpers.py` in JobHunt to build Greenhouse and Candidate. Workday and Oracle are ready to load from their own folders.
2. Open `chrome://extensions`. Reload each updated helper. Right-click its icon, choose **Options** and scroll to **Learned answers**.
3. Check **Learning Mode** in each helper you want to use. The switch saves immediately. Allow Oracle site access if prompted. Refresh any application tabs you already had open.
4. Fill out a supported application. Leave a text field after editing it, or choose an option. Open **Options → Learned answers** to see the question, employer, section, response and any observed menu choices.
5. Check the answer and edit it if needed. Choose **Approve for reuse**. On a matching application, run the helper from the toolbar or use Auto mode. Check the completed form before submitting.

For example, choosing **Job Board** in a Workday source menu creates a pending answer for that employer. After you approve it, the helper can reuse it when the same question and choice appear in the same section. A different employer starts with its own entry. For a general rule such as `LinkedIn | Job Board`, use [Reusable answers](form-helpers.md#reusable-answers).

## Import and review without leaving the form

When Learning Mode is active, look for **Learning** in the bottom left of a recognized form. Its count covers the current employer and section. Select it to see saved answers, approve an answer or exclude a question.

1. Let MyGreenhouse or the employer finish filling the form. Select **Import from current application** to collect eligible visible answers. Import leaves your existing library entries in place and puts new ones into review. Repeat on each section before moving on.
2. Use **Approve all eligible** for the displayed set. In Options this covers all employers. The helper holds recognized sensitive questions for individual review. Always check the entries first.
3. In Options, **Automatically reuse routine answers** lets new manual edits to common source, referral, language and contact preference questions skip review. Imported answers still require review. Enable Auto mode separately if you want forms filled on opening.
4. **Make global** in Options creates an approved fallback across this helper’s employers for the same label, section and control type. Existing employer answers remain more specific. An employer correction awaiting approval blocks the fallback. Oracle has only one employer. Sensitive answers have no global action.
5. **Exclude question** removes all learned copies of that exact normalized question from this helper and blocks matching answers. To exclude before entering a value, paste its label under **Add exclusion** in Options. **Allow again** removes the block. Deleted answers are not restored.

Job codes, requisition numbers, recognized job-specific prompts and ambiguous follow-up questions are skipped. Fill these manually. For example, Robinhood’s job code belongs to one posting. An exclusion does not clear an answer already on the site.

## Check a form before continuing

- **Workday** shows whether learning is on when it recognizes My Information or Application Questions. A prefilled phone prefix does not count as an open menu. For a referral menu, choose the final option and check the saved answer. Nested choices can appear as `External Career Site Sources > Job Board`.
- **Candidate** can show several sections on one screen. On Akamai, the browser address may say section 1 while Application Questions is section 2. Check the section on the saved card. For an unanswered Yes/No prompt, select the answer yourself once and choose **Approve for reuse** in Learning. You can also add a rule with the full question, employer and exact choice. A blank section in a manual rule covers all sections.
- **Oracle** uses **Options → Gender** for the required dropdown. Choose the value you want and save it. With **Keep Oracle’s current choice**, an empty field still needs your input. If you are already on section 3, click the helper icon to prepare it for manual review. Set **Disability information** separately. The default **Leave unchanged** preserves the current choice.

## If you see zero saved

- After updating the helper, reload it in Chrome and refresh the job page. Save any unsaved form work first. Learning cannot recover answers from a closed page or a previous submission.
- Look for the Learning button after verification. Uber’s **Candidate** helper supports both standard Oracle Cloud jobs and the UberCareers jobs/preview route. Its email and verification pages intentionally show no learning panel.
- Imported profile contact fields, empty fields, unchecked boxes and recognized credentials are skipped. Use **Import from current application** for other prefilled values. If the page has a custom menu, select its answer and check the count before leaving.

## Review and correct

- A different answer on the form replaces the saved response and requires fresh approval unless eligible for automatic reuse. An unchanged answer keeps its approval. Clear an obsolete entry with **Delete**.
- **Save correction** updates an approved response directly. Manually configured answer rules take priority. The helper keeps existing form values.
- **Clear learned answers** removes this helper’s entire library after confirmation. Your manually entered settings stay in place.
- Uncheck **Learning Mode** to pause both capture and reuse without deleting entries. This switch does not change any Auto mode, sign-in or submission settings.

## What's covered

| Helper | Where it learns |
| --- | --- |
| Workday | Recognized application steps including questions and disclosures. Skips My Experience and Review. |
| Greenhouse | Supported direct and embedded application forms, including forms that appear after Apply Now. |
| Candidate | Recognized application forms on other Oracle Cloud employers and Uber jobs. |
| Oracle | The Application Questions block. Its existing settings still control the start date, disclosures, signature and submission. |

The helpers recognize labeled text fields, textareas, single-select menus, checkboxes and radio groups. Some custom, multi-select or nested widgets require a manual rule. Only visible, identifiable fields can be captured. Open a menu to learn its available choices. An approved answer can be reused on a different job at the same employer. Avoid approving role-specific prose for general use.

## Privacy

Each extension stores its own unencrypted answer library in the current Chrome profile. Anyone using that profile can read it. The library stays local and is separate from the encrypted Workday sign-in. When a helper fills an application, the employer’s page can read the values. If Oracle Auto Submit is already enabled, approved answers can be included in that submission.

The helpers skip recognized credentials, verification screens, signatures and common identity-number fields. They cannot tell whether you typed private information into an ordinary question. Pause learning before entering anything you do not want saved, including voluntary disclosures. The helpers do not save a browsing history or a recording of your keystrokes.

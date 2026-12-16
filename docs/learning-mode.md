# Learning Mode

Learning Mode remembers answers you enter. Auto mode fills forms. You can turn either one on independently.

## Get started

1. Use your own Chrome profile. On a fresh checkout, run `python tools/build_form_helpers.py` in JobHunt to build Greenhouse and Candidate. Workday and Oracle are ready to load from their own folders.
2. Open `chrome://extensions`. Reload each updated helper. Right-click its icon, choose **Options** and scroll to **Learned answers**.
3. Check **Learning Mode** in each helper you want to use. The switch saves immediately. Allow Oracle site access if prompted. Refresh any application tabs you already had open.
4. Fill out a supported application. Leave a text field after editing it, or choose an option. Open **Options → Learned answers** to see the question, employer, section, response and any observed menu choices.
5. Check the answer and edit it if needed. Choose **Approve for reuse**. On a matching application, run the helper from the toolbar or use Auto mode. Check the completed form before submitting.

For example, choosing **Job Board** in a Workday source menu creates a pending answer for that employer. After you approve it, the helper can reuse it when the same question and choice appear in the same section. A different employer starts with its own entry. For a general rule such as `LinkedIn | Job Board`, use [Reusable answers](form-helpers.md#reusable-answers).

## Review and correct

- A different answer on the form replaces the saved response and requires a fresh approval. An unchanged answer keeps its approval. Clear an obsolete entry with **Delete**.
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

The helpers recognize labeled text fields, textareas, single-select menus, checkboxes and radio groups. Some custom, multi-select or nested widgets require a manual rule. Only visible, identifiable options can be captured. An approved answer can be reused on a different job at the same employer. Avoid approving role-specific prose for general use.

## Privacy

Each extension stores its own unencrypted answer library in the current Chrome profile. Anyone using that profile can read it. The library stays local and is separate from the encrypted Workday sign-in. When a helper fills an application, the employer’s page can read the values. If Oracle Auto Submit is already enabled, approved answers can be included in that submission.

The helpers skip recognized credentials, verification screens, signatures and common identity-number fields. They cannot tell whether you typed private information into an ordinary question. Pause learning before entering anything you do not want saved, including voluntary disclosures. The helpers do not save a browsing history or a recording of your keystrokes.

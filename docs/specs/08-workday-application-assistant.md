# Workday, Greenhouse and Candidate form helpers

## Scope

An applicant can reuse answers across supported employers while retaining control over employer-specific questions. The existing Oracle Apply Helper remains independent and owns Oracle’s own job hosts. Each extension keeps its own opt-in [answer library](../learning-mode.md).

## Behavior

- Workday distinguishes saved selections from open menus. Show approval counts on recognized steps and offer **Fill now** when learning is on and Auto mode is off. This action fills the current step without advancing.
- Open Greenhouse dropdowns on the input and verify the selected answer after the menu closes. Leave an active user edit alone.
- On a single-page Candidate form, identify each question by its own section. Support older entries saved under the first heading on that form.

- Workday runs on HTTPS Workday job URLs. Auto mode begins when a method chooser or application appears. Use My Last Application may sign in on a user-approved site with unlocked credentials. Check the active top-level job, employer site, path and actual email sign-in controls before filling. Never fill a registration form. Pause on errors, verification or conflicting credentials.
- For saved sign-in, derive an AES-GCM key using PBKDF2-SHA256, a fresh salt and 600,000 iterations. Generate a fresh IV on every save. Persist ciphertext only. Keep the unlocked login in extension session storage. Lock and forget remove it. Reusable field answers use separate local settings.
- In Workday Auto mode, keep My Experience unchanged. On recognized steps, check identifiable application terms and conditions, skip unrelated opt-ins and wait for required answers and errors to clear. Click one unambiguous Save and Continue or final Submit after the form settles. Reserve each job URL in extension session storage before automatic submission. Recheck the form and Auto mode before clicking. A failed attempt needs manual review. Toolbar mode alone can only advance My Information and My Experience when enabled.
- Search the Workday referral field using the specific saved rule, approved answer or configured default. For LinkedIn type `link`, choose the unique exact result and verify the selected item. Preserve existing answers and category paths. Stop on an unconfirmed choice.
- Greenhouse recognizes direct board and embedded application paths. Candidate recognizes other Oracle Cloud Candidate Experience tenants and Uber application pages. Both fill visible missing answers and leave navigation, verification and submission to the applicant.
- Match exact normalized labels. Prioritize employer and section together, then employer, then section, then global. Skip ties with different answers. For menus use ordered exact options and nested menu paths. Preserve existing responses and never guess voluntary answers.
- Each helper offers an independent profile, toolbar activation, optional Auto mode and Stop. The panel displays the current employer and section. The two companion builds share the Workday field engine and profile UI without including its login code.

## Answer learning

- Keep learning off initially. On supported applications, observe committed user edits and option selections. Exclude credentials, verification fields, signatures and known identifier fields. Avoid storing raw pages, login details or navigation history.
- Key local entries by employer, section, normalized question and control type. Save one pending response per key, with up to 50 observed choices. Only approved entries can fill a matching empty field. A changed response requires review again except for explicitly enabled routine reuse. Import only visible, eligible answers for review. Bulk approval excludes recognized sensitive questions. Employer answers override global fallbacks. Block job codes and excluded prompts from capture and reuse.
- Learning and Auto mode are independent. Disabling learning suspends capture and reuse. Support per-entry correction, deletion and clearing the library. The Oracle helper limits learning to Application Questions.
- Workday owns the shared field, learning and review scripts. The build copies these scripts into both generated helpers and refreshes the self-contained Oracle extension. Keep the checked-in Oracle copies synchronized.

## Acceptance and release

Run `python tools/build_form_helpers.py`, then `python tests/learning_workflow_smoke.py` (optionally pass `--robinhood` for a network-disconnected form test after the public page loads), `python tests/answer_learning_smoke.py`, `python tests/workday_apply_helper_smoke.py` and `python tests/form_helpers_smoke.py` using Playwright and Chrome for Testing. Check direct and embedded forms, both Workday host families, a lookalike, account switching, an unapproved site, lock and unlock, duplicate attempts, a prefilled experience page, employer overrides, dropdown fallbacks, checkbox and textarea answers, Oracle host exclusion, exact referral selection, application terms, validation pauses and one simulated Workday submission per job. Verify no automatic submission in manual mode or companion helpers. Use intercepted pages with synthetic credentials. Check public job pages with a blank profile before release.

Reload each updated unpacked extension and refresh existing job tabs. Disable Auto mode or the extension to pause assistance. To revert, restore the previous source version, rebuild the companion folders and reload Chrome extensions. Lock or forget sign-in before downgrading.

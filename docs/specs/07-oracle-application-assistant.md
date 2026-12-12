# Oracle application assistant

**Status** — The unpacked Chrome extension supports one-click preparation and optional signing and submission after Oracle verification.

## Purpose

Reduce the repetitive input and page changes in Oracle’s three-section application. The applicant chooses each requisition, reviews Oracle’s terms, and verifies their email. They can have the helper sign and submit after verification using the name saved in their Chrome profile. The first pilot uses requisition 353259 if Oracle still accepts applications for it.

## Applicant workflow

| Screen | Helper behavior | Applicant action |
| --- | --- | --- |
| Oracle job posting | Open **Apply Now** when launched through the toolbar. Fill the configured email. With automatic code requests enabled, check the terms checkbox and click **Next** on the email screen. | Open the intended requisition. Accept the terms and request the code manually if automatic code requests are off. |
| Email verification | Resume when the verified application form appears. | Enter the code and click **Verify**. |
| 1. Contact and address | Check the visible prefilled fields and click **Next** once they are ready. Show any missing required fields or validation messages. | Correct missing or unexpected information if prompted. |
| 2. Education and experience | Wait for the active section, visible saved Education and Experience cards, and the end of loading. Check other visible required fields, then click **Next**. | Review the section if saved entries fail to load or a field needs input. |
| 3. Questions and disclosures | Set Earliest Available Date to 15 calendar days from the current date when Oracle provides that field. Apply saved voluntary choices, flag unanswered required questions, and open the e-signature statement. With sign-and-submit enabled, enter the saved full name and click **Submit** after required fields are complete and Oracle enables the button. | Review any questions or errors the helper flags. When signing manually, read the statement, enter the signature, and click **Submit**. |

## Implementation

- Use a local Chrome extension with a toolbar action on the active Oracle tab. Validate the Oracle careers origin, application path, and requisition before every action. Start a new run from a deliberate click on one job. Resume an active run across a same-origin reload within the same requisition. Auto mode requests optional access to the two Oracle careers origins and starts from the visible first application section after verification. Opting into automatic code requests also starts the helper on the email screen. It checks the recognized Oracle terms after confirming the saved email and requests a code once per run.
- Use the current page indicator and visible controls together. The export for section 1 already contains hidden Education, Experience, and e-signature markup. An element’s presence alone is insufficient to identify the screen.
- In section 2, scope the saved profile cards to the visible Education and Experience blocks. Distinguish a loaded record from the empty **Add** tile. Use DOM changes and a bounded wait so slow loading pauses on the current page with a useful message.
- Use accessible field labels and visible option text for the voluntary answers. The Gender and Veteran Status controls in the export are Oracle comboboxes with a grid popup. Use their visible selections and read back the result. Check Oracle’s custom radio buttons for an existing answer. With empty presets, show an Applicant settings shortcut.
- Keep saved email, name, and optional presets local to the applicant’s Chrome profile. Store no verification codes and collect only stage and error diagnostics. Maintain a separate run for each job tab. Allow one automatic submission attempt per requisition per Chrome session and show that Oracle’s confirmation still needs to be checked.
- Keep JobHunt’s report links as the entry point. Oracle remains the source for the applicant’s profile and application confirmation.

## Load in Chrome

1. Open `chrome://extensions` in the applicant’s Chrome profile. For an existing installation, click **Reload** on Oracle Apply Helper. To install it, enable **Developer mode**, select **Load unpacked**, and choose `tools/oracle-apply-helper`.
2. Right-click the toolbar icon and open **Options**. Save the applicant’s email and voluntary choices once. To run without the toolbar click, check **Auto mode after Oracle verification**, save, and allow Oracle site access when Chrome prompts. After reviewing Oracle’s terms, enable **Accept Oracle’s terms and request the code in Auto mode** to have the helper check the consent box and click **Next** using the saved email. Enter **Full name for e-signature** and enable **Sign and submit in Auto mode** if you want the helper to finish after you verify. This setting is off by default.
3. With Auto mode off, click the helper’s toolbar icon on the Oracle job. With Auto mode on, use Oracle’s **Apply Now**. If automatic code requests are off, accept the terms and click **Next**. Enter the OTP and click **Verify** in Oracle. The helper continues through the saved application sections and fills the saved choices on section 3.
4. If the helper submits, check Oracle’s confirmation. Otherwise, review the application, answer remaining questions, and sign and submit in Oracle. Clicking the toolbar icon on an already-open section 3 prepares the saved choices for manual review.

## Verification

1. Build synthetic test pages from the observed form structure with dummy values. The supplied exports show a job listing, active section 1, and active section 3. Use the hidden section 2 markup as a starting point and verify its actual load transition in the pilot.
2. Verify that one click prepares all three sections, including after a same-origin verification reload. Test late profile cards, a missing required field, an unavailable posting, and a requisition change. Confirm the code-request option checks the terms and clicks the enabled email Next once, then waits for manual OTP. Verify that a conflicting email leaves consent and Next untouched.
3. Verify that saved choices select the intended options, a missing preset shows a setup link, and only unanswered required questions appear in the review list. Cover dates that cross a month or year boundary and validate the resulting date across all three Oracle controls. Verify that preparation alone leaves the signature and Submit untouched. With signing enabled, verify the saved name, a single click after Oracle enables Submit, no repeat attempt from a second tab, and no signature or submission when a required answer is missing.
4. Pilot one job in the applicant’s Chrome profile before adding a shortcut from the report. The applicant enters the code and reviews the final page during the pilot.

### Run the browser tests

Install Playwright in a test environment and run `python -m playwright install chromium`. From the repository root run `python tests/oracle_apply_helper_smoke.py` for the synthetic workflow. Add `--live` to verify that the real extension opens requisition 353259’s email and consent screen with a blank test profile. The live test stops at that screen so the applicant can complete consent and verification during the pilot.

On December 11, 2026 the Chrome fixture passed through all three sections. The real extension also opened requisition 353259 and reached its email and consent screen. The live review-page inspection for requisition 353224 verified the date fields, pill-style radio buttons, and disclosure menu labels. The isolated Chrome workflow exercises automatic preparation after manual OTP. A signed-in live run of the updated helper remains part of the pilot.

## Scope for later

Email verification remains manual in the pilot. Gmail integration would be a separate design decision with its own access and verification checks.

[Chrome documentation on active-tab access](https://developer.chrome.com/docs/extensions/develop/concepts/activeTab)

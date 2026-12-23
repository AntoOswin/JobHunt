# Application helpers for Greenhouse and Candidate Experience

[Learn, review and reuse answers with Learning Mode](learning-mode.md)

## Install

Use a separate Chrome profile for each applicant on a shared laptop. Each helper stores its own contact details and reusable answers locally. Anyone with access to that profile can read them.

1. In a fresh checkout run `python tools/build_form_helpers.py` from JobHunt. Both folders are already built on this laptop.
2. Visit `chrome://extensions`, turn on **Developer mode**, then **Load unpacked**. Select each folder separately.
   - `tools/generated/greenhouse-apply-helper` for direct and embedded Greenhouse job boards.
   - `tools/generated/candidate-apply-helper` for Oracle Cloud Candidate Experience tenants including Akamai, plus Uber job pages. Keep Oracle Apply Helper for Oracle's own jobs.
3. Right-click each extension and choose **Options**. Enter the contact fields you want to reuse. Choose **Auto mode**, then **Save settings**.
4. Open a job and click **Apply** to reveal its form. The panel displays the employer key and section. If Auto mode is off, click the extension icon once the form is open. Use **Stop** to pause this job. Click the icon to restart.
5. Finish sign-in and verification yourself. Review each section and click through to submit yourself. Use MyGreenhouse first if you want it to supply existing answers. The helper fills empty fields and skips existing selections.

After a source update, rerun the build, reload each extension in Chrome and refresh the job tabs. Keep the generated folders in place. Editing generated files directly will lose those changes at the next build.

## Reusable answers

Workday, Greenhouse and Candidate share these rules. Enter each row in **Options → Add answer**. Copy the question as it appears on the form. Spaces, capitalization and a trailing required asterisk are ignored.

| Question | Answer | Employer | Section |
| --- | --- | --- | --- |
| How did you hear about us? | LinkedIn &#124; Job Board | | |
| How did you hear about us? | Job Board > LinkedIn | sample | my information |
| Describe your work | Your own example, including line breaks | reddit | application |
| Contact me about future openings | Yes | sample | |

- A blank employer or section means any. Copy the key from the panel, including any site suffix. Employer-specific rules win, then section-specific rules. Conflicting answers at equal priority are skipped.
- Separate alternatives with a vertical bar. The helper tries them in order and selects only an exact available option. Use a greater-than sign for nested menus. Save a distinct employer rule when the same label has a different meaning.
- For one checkbox, use its label and **Yes** to check it. **No** leaves it unchecked. Existing ticks are preserved. For a group use the legend and separate requested labels with semicolons. For radio buttons use the question and one option.
- For a voluntary disclosure, save only the choice you intend to make. Leave it blank to handle it yourself. Keep passwords, verification codes, signatures and identity document numbers out of the answer list.

## Coverage

Reddit has a direct Greenhouse form. Airbnb reveals an embedded form after **Apply Now**. Custom application sites that only use Greenhouse behind the scenes need separate support. Candidate recognizes standard Oracle Cloud job paths and Uber job or application forms. The original Oracle helper keeps its own settings and automation.

The helper opens Greenhouse dropdowns automatically for saved answers. It waits for the form to confirm a selection. If a custom dropdown stays closed after a retry, open it manually. Close any menu you are editing before asking the helper to fill other controls. Check the page for unmatched choices, multi-select widgets, search suggestions, file uploads or custom employer steps. A filled count indicates the helper attempted an edit. Always check what the site retained before continuing.

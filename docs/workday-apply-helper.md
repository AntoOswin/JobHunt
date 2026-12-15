# Workday Apply Helper

One applicant profile works across employers on English Workday job pages at `*.myworkdayjobs.com` and `*.myworkdaysite.com/recruiting/`. If a company has its own careers site, follow its link to Workday first.

## Set up once

1. Switch to the applicant’s Chrome profile. Open `chrome://extensions`, turn on **Developer mode** and click **Load unpacked**.
2. Select the folder containing **manifest.json** at `tools/workday-apply-helper` in JobHunt. On this laptop, select `A:\Repos\JobHunt\tools\workday-apply-helper`.
3. Open the puzzle icon in Chrome, pin **Workday Apply Helper**, then right-click the helper and select **Options**.
4. Enter the contact details, address and links to reuse. Leave optional fields blank to skip them. For dropdowns use the exact wording Workday displays, such as **United States of America**.
5. Pick a starting method and click **Save settings**. Chrome stores these details locally in this profile. Each employer receives what you enter on its application.

| Starting method | What to expect |
| --- | --- |
| Let me choose | Pick a method from the options this employer offers. |
| Use My Last Application | Workday reuses a previous application with the employer when available. Check its résumé and dates. |
| Autofill with Resume | Select a file when prompted. Workday parses the résumé. |
| Apply Manually | Start with the employer’s form. The helper can still fill recognized empty fields. |

**Auto mode** fills an application when you open it. **Save and continue** is a separate setting. It allows the helper to save your details with the employer and advance through My Information and My Experience. Leave it off to review each page yourself.

For **Reusable answers**, select **Add answer** and copy the exact question and response. Choose answers that work across employers. The helper checks for matches on Application Questions pages and skips ambiguous fields.

## Apply

1. On a job posting, click the pinned helper icon. With Auto mode enabled, you can also use Workday’s **Apply** button. If the saved method is missing, choose one in Workday.
2. Complete account creation, sign-in, verification or résumé upload when prompted. If a new tab opens or a page reload interrupts manual mode, click the helper again on the application.
3. Watch the status panel for missing fields. The helper keeps existing entries. Workday’s résumé import and previous application options supply work and education records. Review those records and add any missing details.
4. Check the employer’s questions and disclosures, then sign and submit in Workday. Look for confirmation from the employer.

**Stop** pauses assistance on the current job. Click the toolbar icon to restart. If the icon shows **!**, refresh the job tab and click again. Employers can customize forms, so finish unfamiliar steps manually.

After updating the extension files, click **Reload** on the helper’s card at `chrome://extensions` and refresh open job tabs.

[Workflow and test coverage](specs/08-workday-application-assistant.md)

# Workday Apply Helper

[Learn, review and reuse answers with Learning Mode](learning-mode.md)

One applicant profile works across employers on English Workday job pages at `*.myworkdayjobs.com` and `*.myworkdaysite.com/recruiting/`. If a company has its own careers site, follow its link to Workday first.

## When the panel says Learning

Learning records answers. Open **Learning** to check how many still need approval. Choose **Approve for reuse** on the answers you want to fill. With Auto mode off, choose **Fill now** to fill this step without advancing. To fill future forms as they open, turn on **Auto mode** and save settings. Approved answers stay with that employer unless you deliberately make an eligible answer global.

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

## Auto mode

**Auto mode can send an application without another click.** Before enabling it, check your saved answers, résumé and previous application. This also applies if Auto mode was on before the update. Turn it off and disable **Save and continue** to review every step manually.

- On recognized Workday steps the helper fills saved answers, checks application terms and conditions, then clicks **Save and Continue**. It leaves **My Experience** unchanged. The separate toolbar setting only advances **My Information** and **My Experience**.
- On a recognized final step it clicks **Submit** once per job URL per extension session. A click does not confirm receipt. Check Workday before retrying. Restarting Chrome or reloading the extension resets the duplicate check.
- Missing required fields, an open selection, validation errors or an unfamiliar page can pause the helper. Complete the field or use **Stop** to take over. Finish verification and any signature yourself.

### How Did You Hear About Us?

In **Options**, the default search is **LinkedIn**. The helper types `link`, waits for an exact **LinkedIn** option and checks that Workday shows it as selected. A similarly named partner program does not qualify. Set another default if appropriate or clear it to choose manually. Saved rules and approved answers take priority. If the search fails, choose a result on the form.

Use **Add answer** to save questions, dropdown choices, voluntary disclosures, checkboxes and multiline responses. For example, enter `LinkedIn | Job Board` in the answer for **How did you hear about us?**. The helper picks the first available choice. Set the employer and section to override it on one site. See the [answer examples](form-helpers.md#reusable-answers).

## Optional sign-in

1. Choose **Use My Last Application**, turn on **Auto mode**, then click **Save settings**.
2. Under **Workday sign-in**, paste one full HTTPS Workday job URL per approved employer career site, one per line. Different career sites at one employer may need separate links.
3. Enter the shared sign-in email and password in the extension only. Choose a separate local unlock phrase of at least 12 characters. Click **Save and unlock**.
4. After Chrome restarts or you reload the extension, enter just the unlock phrase and click **Unlock**. **Lock** removes the unlocked copy. **Forget sign-in** also deletes the encrypted copy. If you lose the phrase, enter your details again and save.

The helper stores the password, email and approved site list as encrypted data in the Chrome profile. The unlocked copy stays in extension session storage. Contact details and reusable answers are separate, unencrypted local settings. Lock the helper before sharing the browser, and use separate Chrome profiles for different applicants.

On an approved site, click **Apply**. The helper chooses **Use My Last Application**, switches from Create Account to Sign In when needed, and chooses **Sign in with email** if offered. It attempts the recognized email form once. It pauses for other sign-in flows, account creation, verification or mismatched saved credentials. Review any login error in Workday before retrying manually.

## Apply

1. On a job posting, click the pinned helper icon. With Auto mode enabled, you can also use Workday’s **Apply** button. If the saved method is missing, choose one in Workday.
2. Complete account creation, sign-in, verification or résumé upload when prompted. If a new tab opens or a page reload interrupts manual mode, click the helper again on the application.
3. Watch the status panel for missing fields. The helper keeps existing entries. Workday’s résumé import and previous application options supply work and education records. Review those records and add any missing details.
4. In manual mode, review the questions and disclosures and submit in Workday. In Auto mode, watch the panel for any steps that still need your input. Check for the employer’s confirmation in either mode.

**Stop** pauses assistance on the current job. Click the toolbar icon to restart. If the icon shows **!**, refresh the job tab and click again. Employers can customize forms, so finish unfamiliar steps manually.

After updating the extension files, click **Reload** on the helper’s card at `chrome://extensions` and refresh open job tabs.

[Workflow and test coverage](specs/08-workday-application-assistant.md)

# Oracle Apply Helper setup guide

[Learn, review and reuse answers with Learning Mode](learning-mode.md)

Oracle Apply Helper is a Chrome extension for Oracle Careers. It can move through the three application sections using your Oracle profile. You choose the job and enter the email verification code yourself. Requesting the code and signing and submitting are separate options.

## 1. Load the extension in Chrome

You need Google Chrome and a local copy of JobHunt. If you downloaded it as a ZIP, extract it first. The extension works directly in Chrome and requires no Python or PyCharm setup.

1. Open the Chrome profile you use to apply for jobs. On a shared computer, check the profile icon in Chrome before continuing.
2. Type **chrome://extensions** in the address bar. Turn on **Developer mode**, then click **Load unpacked**.
3. Select **tools/oracle-apply-helper** inside your JobHunt folder. Choose the folder containing **manifest.json**.
4. Look for the **Oracle Apply Helper** card. Open Chrome’s **Extensions** menu (the puzzle icon) and pin the helper so you can reach it from the toolbar. [Chrome’s illustrated installation instructions](https://developer.chrome.com/docs/extensions/get-started/tutorial/hello-world#load-unpacked)

![Chrome Extensions page with Developer mode on, Load unpacked at the top, and the Oracle Apply Helper card below](images/oracle-apply-helper/chrome-extensions.png)

## 2. Save your settings

Right-click the pinned helper icon and select **Options**. You can also open **Details** on the helper’s card at **chrome://extensions** and select **Extension options**.

1. Enter the email address tied to your Oracle Careers profile. Choose which voluntary answers you want the helper to fill. Fields you leave at **Keep Oracle’s current choice** stay as they are on the form. Leaving all race boxes clear also keeps Oracle’s current choices.
   Under **Disability information**, choose the exact response to use or **Leave unchanged**. A conflicting answer on the form pauses Auto Submit. If this installation has an ignored `applicant.local.json`, its disability preference applies only to a matching saved name with no previous setting. Saving an explicit choice, including **Leave unchanged**, takes priority. The local file is absent on a fresh clone.
2. Choose how far the helper should go.

   | Setting | When to use it |
   | --- | --- |
   | **Auto mode after Oracle verification** | Start the helper automatically when Oracle opens section 1 after you click **Verify**. With this off, start it from the Chrome toolbar. |
   | **Accept Oracle’s terms and request the code in Auto mode** | After you’ve reviewed Oracle’s terms, enable this to use your saved email, check Oracle’s terms box, and click **Next** when you open an application. |
   | **Sign and submit in Auto mode** | Enable this and fill **Full name for e-signature** if you want the helper to sign and click **Submit** once required fields are complete. Leave it off when you want to review and submit each application yourself. |

3. Click **Save settings**. If Chrome prompts for access to Oracle Careers, allow it to enable Auto mode. Look for **Saved in this Chrome profile**.

For a first run, try Auto mode with **Sign and submit in Auto mode** off so you can review section 3. The screenshot uses example details. Use your own information and disclosure choices.

![Oracle Apply Helper settings filled with example data, with Auto mode and automatic code requests checked and sign-and-submit left unchecked](images/oracle-apply-helper/helper-options.png)

## 3. Apply for a job

1. Open an Oracle job from the JobHunt report or Oracle Careers. Check the title and location. With Auto mode on, click Oracle’s **Apply Now**. With Auto mode off, click the **Oracle Apply Helper** icon on the posting.
2. The helper clicks **OK** if Oracle shows **Before you apply**. Check that your résumé and application agree before submitting. Oracle warns that you cannot edit afterward. On Oracle’s email screen, the helper can check the terms box and click **Next** if automatic code requests are enabled. Otherwise, review and check the box yourself, then click **Next**.

   ![Oracle’s email screen with the email field, I agree with the terms and conditions checkbox, and Next button](images/oracle-apply-helper/oracle-email.png)

3. Open your email, enter the verification code on the Oracle page, and click **Verify**. The helper continues after Oracle accepts the code. The example below shows the helper’s prompt. Oracle’s live screen may display a separate box for each digit.

   ![Simulated verification screen with a blank verification code field, a Verify button, and the helper’s prompt to enter the code](images/oracle-apply-helper/verification-example.png)

4. The helper checks contact details, waits for saved education and experience, then fills eligible fields in section 3. When **Earliest Available Date** is present, it sets it to 15 calendar days from today. If the helper lists missing fields, complete them in Oracle.
5. With sign-and-submit off, read the e-signature statement, enter your name, and click **Submit**. With it on, the helper handles the **Before submitting** accuracy notice when Full Name gets focus. It checks for the expected text and OK button, then rechecks the form before signing. An unfamiliar dialog stops automatic signing. Clicking Full Name yourself after a pause can dismiss the recognized notice without restarting submission. Review your application and résumé for accuracy before enabling this option. Check Oracle’s confirmation or **My Applications** to confirm the result.

## Troubleshooting and updates

| What you see | What to do |
| --- | --- |
| The helper icon is missing | Check you’re in the Chrome profile where you loaded the extension. Open **Extensions** in the toolbar and pin it. |
| The terms checkbox or **Next** stays untouched | Check that both Auto mode and automatic code requests are enabled and saved. The email on Oracle must match the saved email. If needed, review the terms and click **Next** manually. |
| The code didn’t arrive | Check the inbox and spam folder for the address Oracle shows. Use **Send New Code** on Oracle if you need another one. |
| It stopped at **Next** or before **Submit** | Read the helper’s message. Check for a required question, a validation error, or education and experience that haven’t loaded. Finish any unresolved fields in Oracle. |
| It says **Submit clicked** | Check Oracle for confirmation or look in **My Applications** before trying again. |
| You updated the JobHunt files | Open **chrome://extensions**, click **Reload** on the Oracle Apply Helper card, and refresh any Oracle job tabs you already had open. [Chrome’s reload instructions](https://developer.chrome.com/docs/extensions/get-started/tutorial/hello-world#reload) |

[Developer spec and test instructions](specs/07-oracle-application-assistant.md)

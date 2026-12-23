"""Run the one-click Oracle extension in a disposable Chrome for Testing profile."""

import argparse
import json
from contextlib import contextmanager, suppress
from datetime import date, timedelta
from pathlib import Path
from shutil import copytree
from subprocess import CREATE_NO_WINDOW, DEVNULL, Popen, TimeoutExpired
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from playwright.sync_api import Error, expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "tools" / "oracle-apply-helper"
FIXTURE = ROOT / "tests" / "fixtures" / "oracle_apply_helper.html"
JOB = "https://eeho.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/jobsearch/job/353259/"


@contextmanager
def chrome_with_helper(chromium, *, preauthorize_auto=False, extension_folder=EXTENSION):
    with TemporaryDirectory(prefix="jobhunt-helper-smoke-", ignore_cleanup_errors=True) as profile:
        extension_name = json.loads((extension_folder / 'manifest.json').read_text(encoding='utf-8'))['name']
        if preauthorize_auto:
            # The synthetic Oracle origin stands in for Chrome's permission prompt.
            # The loaded production extension keeps its optional permissions.
            extension_folder = Path(profile) / "fixture-extension"
            copytree(EXTENSION, extension_folder)
            manifest_file = extension_folder / "manifest.json"
            data = json.loads(manifest_file.read_text(encoding="utf-8"))
            data["host_permissions"] = data["optional_host_permissions"]
            manifest_file.write_text(json.dumps(data), encoding="utf-8")
        process = Popen(
            [
                chromium.executable_path, "--headless=new", f"--user-data-dir={profile}",
                "--remote-debugging-address=127.0.0.1", "--remote-debugging-port=0",
                "--enable-unsafe-extension-debugging", "--no-first-run", "--disable-background-networking",
                f"--load-extension={extension_folder}", "about:blank",
            ],
            stdout=DEVNULL, stderr=DEVNULL, creationflags=CREATE_NO_WINDOW,
        )
        cdp = None
        try:
            port_file = Path(profile) / "DevToolsActivePort"
            deadline = monotonic() + 15
            while not port_file.exists() and process.poll() is None and monotonic() < deadline:
                sleep(0.1)
            port = port_file.read_text().splitlines()[0]
            browser = chromium.connect_over_cdp(f"http://127.0.0.1:{port}")
            cdp = browser.new_browser_cdp_session()
            extension, = (entry for entry in cdp.send("Extensions.getExtensions")["extensions"]
                          if entry["name"] == extension_name and entry["enabled"])
            yield browser.contexts[0], cdp, extension["id"]
        finally:
            if cdp:
                with suppress(Error):
                    cdp.send("Browser.close")
            try:
                process.wait(timeout=8)
            except TimeoutExpired:
                process.terminate()
                process.wait(timeout=8)


def trigger_action(cdp, extension_id, page):
    page.bring_to_front()
    targets = cdp.send("Target.getTargets", {"filter": [{"type": "tab"}, {"exclude": True}]})["targetInfos"]
    target, = (entry for entry in targets if entry["url"] == page.url)
    cdp.send("Extensions.triggerAction", {"id": extension_id, "targetId": target["targetId"]})


def save_choices(context, extension_id, *, auto=False, auto_code=False, auto_submit=False):
    options = context.new_page()
    options.goto(f"chrome-extension://{extension_id}/options.html")
    save = options.get_by_role("button", name="Save settings")
    expect(save).to_be_enabled()
    assert options.evaluate("""() => {
      const deadline = new Date(2026, 11, 25, 12);
      const start = oracleEarliestDate(deadline);
      return start.getFullYear() === 2027 && start.getMonth() === 0 && start.getDate() === 9 &&
        deadline.getDate() === 25;
    }"""), "Start date did not roll into the next year"
    options.get_by_label("Email address").fill("candidate@example.test")
    options.get_by_label("Ethnicity").select_option("no")
    options.get_by_label("Asian", exact=True).check()
    options.get_by_label("Gender").select_option("Male")
    options.get_by_label("Veteran status").select_option("I CHOOSE NOT TO SELF-IDENTIFY")
    options.get_by_label("Auto mode after Oracle verification").set_checked(auto)
    if auto_code:
        options.get_by_label("Accept Oracle’s terms and request the code in Auto mode").check()
    options.get_by_label("Full name for e-signature").fill("Example Candidate")
    if auto_submit:
        options.get_by_label("Disability information").select_option(index=2)
        options.get_by_label("Sign and submit in Auto mode").check()
    save.click()
    expect(options.get_by_role("status")).to_have_text("Saved in this Chrome profile.")
    registered = options.evaluate("async () => await chrome.scripting.getRegisteredContentScripts()")
    assert any(script["id"] == "oracle-auto-mode" for script in registered) == auto
    options.close()


def verify_email(page, *, entered_by_helper=True):
    if entered_by_helper:
        expect(page.locator("#email")).to_have_value("candidate@example.test")
    else:
        expect(page.locator("#email")).to_have_value("")
        page.locator("#email").fill("candidate@example.test")
    expect(page.locator("#legal-disclaimer-checkbox")).not_to_be_checked()
    assert page.evaluate("actions") == {"apply": 1, "request": 0, "verify": 0, "next": 0, "submit": 0}
    page.get_by_text("I agree with the terms and conditions", exact=True).click()
    page.locator("#request").click()
    expect(page.locator("#pin-code-1")).to_be_visible()
    expect(page.locator("#pin-code-1")).to_have_value("")
    assert page.evaluate("actions.verify") == 0

    page.locator("#pin-code-1").fill("123456")
    page.locator("#verify").click()


def expect_start_date(page):
    start = date.today() + timedelta(days=15)
    expect(page.locator("#year-earliestAvailableDate-39")).to_have_value(str(start.year))
    expect(page.locator("#month-earliestAvailableDate-39")).to_have_value(start.strftime("%B"))
    expect(page.locator("#day-earliestAvailableDate-39")).to_have_value(str(start.day))


def finish_profile(page, badge):
    expect(page.locator("#step")).to_have_text("2")
    expect(badge).to_contain_text("Waiting for your saved Education and Experience records")
    assert page.evaluate("actions.next") == 1
    page.locator("#saved-experience").evaluate("(element) => { element.hidden = false; }")
    page.locator("#profile").evaluate("(element) => { element.removeAttribute('aria-busy'); }")
    expect(page.locator("#step")).to_have_text("3")
    expect(badge).to_contain_text("Saved voluntary choices applied")


def local_checks(chromium):
    with chrome_with_helper(chromium) as (context, cdp, extension_id):
        page = context.pages[0]
        context.route("https://eeho.fa.us2.oraclecloud.com/**", lambda route: route.fulfill(path=FIXTURE))
        badge = page.locator("#oracle-apply-helper-notice").get_by_role("status")

        page.goto(JOB)
        page.evaluate("showStep(3)")
        trigger_action(cdp, extension_id, page)
        expect(badge).to_contain_text("Save voluntary choices in Applicant settings")
        expect(badge).to_contain_text("No Gender choice is saved")
        expect(page.get_by_role("button", name="Applicant settings")).to_be_visible()
        expect(page.locator("#race-2")).not_to_be_checked()
        print("PASS: a run without presets says how to set them up.", flush=True)

        save_choices(context, extension_id)
        page.goto(JOB)
        page.evaluate("""() => {
          showStep(3);
          const list = document.querySelector('#gender-options');
          // Current Oracle uses a listbox with four options, not the older grid.
          const input = document.querySelector('#gender-field');
          input.required = false;
          input.setAttribute('aria-required', 'true');
          list.setAttribute('role', 'listbox');
          list.innerHTML = ['Female','Male','Nonbinary','Do not wish to disclose']
            .map(text => '<div class="cx-select__list-item" role="option">' + text + '</div>').join('');
          list.onclick = event => {
            input.value = event.target.innerText;
            list.hidden = true;
            input.setAttribute('aria-expanded', 'false');
          };
          window.picks = 0;
          list.addEventListener('click', () => {
            if (++window.picks === 1) setTimeout(() => {
              document.querySelector('#gender-field').value = '';
            }, 200);
          });
        }""")
        trigger_action(cdp, extension_id, page)
        expect(badge).to_contain_text("Saved voluntary choices applied", timeout=9500)
        assert page.evaluate("window.picks") == 2
        expect(page.locator("#gender-field")).to_have_value("Male")
        assert page.evaluate("actions.submit") == 0
        print("PASS: a cleared Gender picker is retried and validated after settling.", flush=True)
        page.goto(JOB + "?guidance")
        trigger_action(cdp, extension_id, page)
        verify_email(page)
        finish_profile(page, badge)
        assert page.evaluate("actions.next") == 2
        expect(badge).to_contain_text("Example job question?")
        expect(badge).not_to_contain_text("Additional instructions")
        expect(badge).not_to_contain_text("Already answered question")
        expect(page.locator("#race-2")).to_be_checked()
        expect(page.locator("#hispanic")).not_to_be_checked()
        expect_start_date(page)
        expect(page.locator("#gender-field")).to_have_value("Male")
        expect(page.locator("#veteran-field")).to_have_value("I CHOOSE NOT TO SELF-IDENTIFY")
        expect(page.locator("#statement")).to_be_visible()
        expect(page.locator("#unanswered [role=radio]")).to_have_attribute("aria-checked", "false")
        expect(page.locator("#signature")).to_have_value("")
        assert page.evaluate("actions.submit") == 0
        print("PASS: one toolbar click prepared sections 1–3 with manual terms, OTP, signature, and submit.", flush=True)

        page.goto(JOB)
        page.evaluate("showStep(3)")
        trigger_action(cdp, extension_id, page)
        expect(badge).to_contain_text("Saved voluntary choices applied")
        expect(page.locator("#race-2")).to_be_checked()
        expect(page.locator("#gender-field")).to_have_value("Male")
        print("PASS: one click also fills an already-open section 3.", flush=True)

        page.goto(JOB + "?reload=1")
        trigger_action(cdp, extension_id, page)
        verify_email(page)
        finish_profile(page, badge)
        expect(page.locator("#gender-field")).to_have_value("Male")
        print("PASS: the initial click survives a same-origin document reload after verification.", flush=True)

        page.goto(JOB)
        page.evaluate("showStep(1); document.getElementById('postal').value = '';")
        trigger_action(cdp, extension_id, page)
        expect(badge).to_contain_text("Postal Code", timeout=15000)
        assert page.evaluate("actions.next") == 0

        page.goto(JOB)
        page.evaluate("showStep(2)")
        trigger_action(cdp, extension_id, page)
        expect(badge).to_contain_text("Waiting for your saved Education and Experience records")
        page.evaluate("history.pushState(null, '', location.pathname.replace('353259', '353260'));")
        expect(badge).to_contain_text("changed jobs")
        assert page.evaluate("actions.next") == 0

        page.goto(JOB)
        page.locator("#apply").evaluate("(button) => { button.disabled = true; }")
        trigger_action(cdp, extension_id, page)
        expect(badge).to_contain_text("Apply Now is unavailable", timeout=18000)
        assert page.evaluate("actions.apply") == 0
        print("PASS: missing fields, changed jobs, and unavailable postings pause the helper.", flush=True)


def auto_checks(chromium):
    with chrome_with_helper(chromium, preauthorize_auto=True) as (context, cdp, extension_id):
        page = context.pages[0]
        context.route("https://eeho.fa.us2.oraclecloud.com/**", lambda route: route.fulfill(path=FIXTURE))
        badge = page.locator("#oracle-apply-helper-notice").get_by_role("status")
        save_choices(context, extension_id, auto=True)

        for reloads in (False, True):
            url = JOB.replace("353259", "353260") + "?reload=1" if reloads else JOB
            page.goto(url)
            page.get_by_role("button", name="Apply Now").click()
            expect(badge).to_have_count(0)
            verify_email(page, entered_by_helper=False)
            finish_profile(page, badge)
            expect_start_date(page)
            expect(page.locator("#signature")).to_have_value("")
            assert page.evaluate("actions.submit") == 0
        print("PASS: Auto mode starts after manual OTP, including a full page reload, and sets the elapsed 15-day date. The date calculation also passed a year boundary.", flush=True)

        save_choices(context, extension_id, auto=False)
        page.goto(JOB.replace("353259", "353261"))
        page.get_by_role("button", name="Apply Now").click()
        verify_email(page, entered_by_helper=False)
        expect(page.locator("#step")).to_have_text("1")
        expect(badge).to_have_count(0)
        print("PASS: turning Auto mode off returns preparation to the toolbar.", flush=True)


def auto_code_checks(chromium):
    with chrome_with_helper(chromium, preauthorize_auto=True) as (context, cdp, extension_id):
        context.route("https://eeho.fa.us2.oraclecloud.com/**", lambda route: route.fulfill(path=FIXTURE))
        save_choices(context, extension_id, auto=True, auto_code=True)
        page = context.pages[0]
        badge = page.locator("#oracle-apply-helper-notice").get_by_role("status")
        for toolbar in (False, True):
            page.goto(JOB.replace("353259", "353260") + "?reload=1&guidance" if toolbar else JOB + "?guidance")
            if toolbar:
                trigger_action(cdp, extension_id, page)
            else:
                page.get_by_role("button", name="Apply Now").click()
            expect(page.locator("#pin-code-1")).to_be_visible()
            assert page.url.endswith("/apply/email")
            expect(badge).to_contain_text("Enter the code from Oracle and click Verify")
            expect(page.locator("#email")).to_have_value("candidate@example.test")
            expect(page.locator("#legal-disclaimer-checkbox")).to_be_checked()
            expect(page.locator("#pin-code-1")).to_have_value("")
            assert page.evaluate("actions") == {"apply": 1, "request": 1, "verify": 0, "next": 0, "submit": 0}
            page.locator("#pin-code-1").fill("123456")
            page.locator("#verify").click()
            finish_profile(page, badge)

        page.goto(JOB.replace("353259", "353261"))
        page.locator("#email").evaluate("(field) => { field.value = 'other@example.test'; }")
        page.get_by_role("button", name="Apply Now").click()
        expect(badge).to_contain_text("different email")
        expect(page.locator("#legal-disclaimer-checkbox")).not_to_be_checked()
        assert page.evaluate("actions.request") == 0
        print("PASS: Auto mode checks Oracle’s terms and clicks enabled Next exactly once, then waits for manual OTP. A conflicting email stops before consent.", flush=True)


def auto_submit_checks(chromium):
    with chrome_with_helper(chromium, preauthorize_auto=True) as (context, cdp, extension_id):
        context.route("https://eeho.fa.us2.oraclecloud.com/**", lambda route: route.fulfill(path=FIXTURE))
        save_choices(context, extension_id, auto=True, auto_submit=True)
        page = context.pages[0]
        badge = page.locator("#oracle-apply-helper-notice").get_by_role("status")

        page.goto(JOB)
        page.get_by_role("button", name="Apply Now").click()
        verify_email(page, entered_by_helper=False)
        finish_profile(page, badge)
        expect(badge).to_contain_text("Example job question?")
        expect(page.locator("#signature")).to_have_value("")
        assert page.evaluate("actions.submit") == 0

        next_job = JOB.replace("353259", "353260")
        page.goto(next_job)
        page.evaluate("showStep(3)")
        trigger_action(cdp, extension_id, page)
        expect(badge).to_contain_text("Saved voluntary choices applied")
        expect(page.locator("#signature")).to_have_value("")
        assert page.evaluate("actions.submit") == 0
        print("PASS: Auto Submit leaves a missing application answer and existing section 3 for review.", flush=True)

        def start_ready_application(tab, job, *, toolbar=False):
            tab.goto(job)
            tab.locator("#unanswered [role=radio]").evaluate("(radio) => radio.setAttribute('aria-checked', 'true')")
            if toolbar:
                trigger_action(cdp, extension_id, tab)
            else:
                tab.get_by_role("button", name="Apply Now").click()
            verify_email(tab, entered_by_helper=toolbar)
            expect(tab.locator("#step")).to_have_text("2")
            tab.locator("#saved-experience").evaluate("(element) => { element.hidden = false; }")
            tab.locator("#profile").evaluate("(element) => { element.removeAttribute('aria-busy'); }")

        page.add_init_script("""document.addEventListener('DOMContentLoaded', () => {
            const dialog = document.createElement('dialog');
            dialog.innerHTML = '<h2>Before submitting</h2><p>Important: Ensure your resume and job application contain accurate and identical information.</p><p>You will not be able to edit after submission.</p><button>OK</button>';
            if (location.search.includes("unexpected")) dialog.querySelector("h2").textContent = "Replace document";
            document.body.append(dialog);
            window.ack = 0;
            dialog.querySelector("button").onclick = () => { window.ack++; dialog.close(); };
            document.getElementById("signature").addEventListener("focus", () => {
                setTimeout(() => dialog.showModal(), 120);
            }, {once:true});
        })""")
        page.goto(next_job)
        page.evaluate("showStep(3)")
        expect(page.locator("#signature")).to_have_value("")
        page.locator("#signature").click()
        page.wait_for_function("window.ack === 1", timeout=4000)
        assert page.evaluate("actions.submit") == 0
        expect(page.locator("#signature")).to_have_value("")
        print("PASS: manual focus handles the known notice without starting a submission.", flush=True)

        # A committed Oracle selection can move out of the editable search box.
        page.add_init_script("""document.addEventListener('DOMContentLoaded', () => {
            const input = document.querySelector('#gender-field');
            const row = input.parentElement;
            row.classList.add('input-row');
            document.querySelector('#gender-options').addEventListener('click', () => {
              setTimeout(() => {
                input.value = '';
                input.required = false;
                input.setAttribute('aria-required', 'true');
                row.classList.add('input-row--filled');
                row.insertAdjacentHTML('beforeend','<span>Male</span><button type="button" class="icon-clear">Clear</button>');
              }, 100);
            });
        })""")
        start_ready_application(page, next_job)
        expect(badge).to_contain_text("Submit clicked. Check Oracle for the application confirmation.")
        expect(page.locator("#signature")).to_have_value("Example Candidate")
        assert page.evaluate("submittedName") == "Example Candidate"
        expect(page.locator("[id$=ORA_PER_NO_US]")).to_be_checked()
        expect(page.locator("[id$=ORA_PER_NO_ANSWER_US]")).not_to_be_checked()
        expect(page.locator("#gender-field")).to_have_value("")
        assert page.evaluate("actions.submit") == 1

        assert page.evaluate("window.ack") == 1
        print("PASS: recognized the Before submitting dialog exactly once.", flush=True)

        start_ready_application(page, JOB.replace("353259", "353269") + "?unexpected")
        expect(badge).to_contain_text("Review the open Oracle dialog")
        assert page.evaluate("[window.ack, actions.submit]") == [0, 0]
        expect(page.locator("#signature")).to_have_value("")
        print("PASS: an unrelated dialog prevents signature and submission.", flush=True)

        page.add_init_script("""document.addEventListener('DOMContentLoaded', () => {
          if (location.search.includes("different-answer"))
            document.querySelector('[id$=ORA_PER_NO_ANSWER_US]').checked = true;
        })""")
        start_ready_application(page, JOB.replace("353259", "353270") + "?different-answer")
        expect(badge).to_contain_text("existing disability answer differs")
        expect(page.locator("[id$=ORA_PER_NO_ANSWER_US]")).to_be_checked()
        expect(page.locator("#signature")).to_have_value("")
        assert page.evaluate("actions.submit") == 0
        print("PASS: conflicting disability answer preserved without signing or submitting.", flush=True)

        duplicate = context.new_page()
        start_ready_application(duplicate, next_job)
        expect(duplicate.locator("#oracle-apply-helper-notice").get_by_role("status")).to_contain_text(
            "already attempted to finish this requisition",
        )
        expect(duplicate.locator("#signature")).to_have_value("")
        assert duplicate.evaluate("actions.submit") == 0
        duplicate.close()
        print("PASS: Auto Submit fills the saved name, waits for Submit, and clicks once across tabs.", flush=True)

        start_ready_application(page, JOB.replace("353259", "353261"), toolbar=True)
        expect(badge).to_contain_text("Submit clicked")
        assert page.evaluate("submittedName") == "Example Candidate"
        assert page.evaluate("actions.submit") == 1
        print("PASS: Opted-in Auto Submit also works when the toolbar opens the application before manual OTP.", flush=True)


def live_check(chromium):
    with chrome_with_helper(chromium) as (context, cdp, extension_id):
        page = context.pages[0]
        page.goto(JOB, wait_until="domcontentloaded")
        expect(page.get_by_role("heading", name="Senior Core Infrastructure Engineer, FastConnect")).to_be_visible(
            timeout=25000,
        )
        trigger_action(cdp, extension_id, page)
        expect(page.get_by_role("textbox", name="Email Address")).to_have_value("", timeout=18000)
        expect(page.locator("#legal-disclaimer-checkbox")).not_to_be_checked()
        expect(page.locator("#oracle-apply-helper-notice").get_by_role("status")).to_contain_text(
            "Complete Oracle’s email, terms and verification steps.",
        )
        assert page.url.rstrip("/").endswith("/job/353259/apply/email")
        print("PASS: the real extension opened requisition 353259’s live email and consent screen "
              "with blank email and untouched consent.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Check Oracle requisition 353259 through the email screen")
    args = parser.parse_args()
    with sync_playwright() as playwright:
        if args.live:
            live_check(playwright.chromium)
        else:
            local_checks(playwright.chromium)
            auto_checks(playwright.chromium)
            auto_code_checks(playwright.chromium)
            auto_submit_checks(playwright.chromium)

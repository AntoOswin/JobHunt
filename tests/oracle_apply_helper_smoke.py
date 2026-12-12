"""Run the actual toolbar popup in a disposable Chrome for Testing profile."""

import argparse
import json
from contextlib import contextmanager, suppress
from pathlib import Path
from subprocess import CREATE_NO_WINDOW, DEVNULL, Popen, TimeoutExpired
from tempfile import TemporaryDirectory
from time import monotonic, sleep

from playwright.sync_api import Error, expect, sync_playwright


ROOT = Path(__file__).resolve().parents[1]
EXTENSION = ROOT / "tools" / "oracle-apply-helper"
FIXTURE = ROOT / "tests" / "fixtures" / "oracle_apply_helper.html"
JOB = "https://eeho.fa.us2.oraclecloud.com/hcmUI/CandidateExperience/en/sites/jobsearch/job/353259/"


@contextmanager
def chrome_with_helper(chromium):
    with TemporaryDirectory(prefix="jobhunt-oracle-smoke-", ignore_cleanup_errors=True) as profile:
        process = Popen(
            [
                chromium.executable_path, "--headless=new", f"--user-data-dir={profile}",
                "--remote-debugging-address=127.0.0.1", "--remote-debugging-port=0",
                "--enable-unsafe-extension-debugging", "--no-first-run", "--disable-background-networking",
                f"--load-extension={EXTENSION}", "about:blank",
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
                          if entry["name"] == "Oracle Apply Helper" and entry["enabled"])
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


def run_popup(cdp, extension_id, page, command, *, save_settings=False):
    page.bring_to_front()
    targets = cdp.send("Target.getTargets", {"filter": [{"type": "tab"}, {"exclude": True}]})["targetInfos"]
    target, = (entry for entry in targets if entry["url"] == page.url)
    popup_url = f"chrome-extension://{extension_id}/popup.html"
    old_popups = {entry["targetId"] for entry in cdp.send("Target.getTargets")["targetInfos"]
                  if entry["url"] == popup_url}
    cdp.send("Extensions.triggerAction", {"id": extension_id, "targetId": target["targetId"]})
    deadline = monotonic() + 8
    while monotonic() < deadline:
        popup = next((item for item in cdp.send("Target.getTargets")["targetInfos"]
                      if item["url"] == popup_url and item["targetId"] not in old_popups), None)
        if popup:
            break
        page.wait_for_timeout(75)
    else:
        raise AssertionError("The Oracle toolbar action did not open its popup")

    session = cdp.send("Target.attachToTarget", {"targetId": popup["targetId"], "flatten": False})["sessionId"]
    responses = {}

    def receive(message):
        if message["sessionId"] == session:
            data = json.loads(message["message"])
            if "id" in data:
                responses[data["id"]] = data

    cdp.on("Target.receivedMessageFromTarget", receive)
    try:
        popup_run = """
        async ({command, save}) => {
          const waitFor = async predicate => {
            for (let attempt = 0; attempt < 100; attempt++) {
              const value = predicate();
              if (value) return value;
              await new Promise(resolve => setTimeout(resolve, 50));
            }
            throw new Error(document.querySelector('#status')?.textContent || 'Popup timed out');
          };
          const form = await waitFor(() => document.getElementById('race-choices')?.children.length &&
            document.querySelector('form'));
          if (save) {
            form.elements.email.value = 'candidate@example.test';
            form.elements.ethnicity.value = 'no';
            form.elements.useRaces.checked = true;
            form.querySelector('[name="race"][value="Asian"]').checked = true;
            form.elements.gender.value = 'Example gender response';
            form.elements.veteran.value = 'Example veteran response';
            form.requestSubmit();
            await waitFor(() => document.getElementById('status').textContent.includes('Saved'));
          }
          document.querySelector('[data-command="' + command + '"]').click();
          await waitFor(() => document.getElementById('status').textContent.includes('Started'));
          return true;
        }
        """
        expression = f"({popup_run})({json.dumps({'command': command, 'save': save_settings})})"
        message = {"id": 1, "method": "Runtime.evaluate", "params": {
            "expression": expression, "awaitPromise": True, "returnByValue": True,
        }}
        cdp.send("Target.sendMessageToTarget", {"sessionId": session, "message": json.dumps(message)})
        deadline = monotonic() + 8
        while 1 not in responses and monotonic() < deadline:
            page.wait_for_timeout(75)
        assert responses.get(1, {}).get("result", {}).get("result", {}).get("value") is True, responses
    finally:
        cdp.remove_listener("Target.receivedMessageFromTarget", receive)



def local_checks(chromium):
    with chrome_with_helper(chromium) as (context, cdp, extension_id):
        page = context.pages[0]
        context.route("https://eeho.fa.us2.oraclecloud.com/**", lambda route: route.fulfill(path=FIXTURE))
        page.goto(JOB)
        run_popup(cdp, extension_id, page, "prepare", save_settings=True)

        expect(page.locator("#email")).to_have_value("candidate@example.test")
        expect(page.locator("#terms")).not_to_be_checked()
        assert page.evaluate("actions") == {"apply": 1, "request": 0, "verify": 0, "next": 0, "submit": 0}
        page.locator("#terms").check()
        page.locator("#request").click()
        expect(page.locator("#otp")).to_be_visible()
        expect(page.locator("#otp")).to_have_value("")
        assert page.evaluate("actions.verify") == 0

        page.locator("#otp").fill("123456")
        page.locator("#verify").click()
        expect(page.locator("#step")).to_have_text("2")
        badge = page.locator("#oracle-apply-helper-notice").get_by_role("status")
        expect(badge).to_contain_text("Waiting for your saved Education and Experience records")
        assert page.evaluate("actions.next") == 1
        page.locator("#saved-experience").evaluate("(element) => { element.hidden = false; }")
        page.locator("#profile").evaluate("(element) => { element.removeAttribute('aria-busy'); }")
        expect(page.locator("#step")).to_have_text("3")
        expect(badge).to_contain_text("Section 3 is ready")
        assert page.evaluate("actions.next") == 2
        expect(page.locator("#race-2")).not_to_be_checked()
        expect(page.locator("#signature")).to_have_value("")

        run_popup(cdp, extension_id, page, "review")
        expect(badge).to_contain_text("Example job question")
        expect(page.locator("#race-2")).to_be_checked()
        expect(page.locator("#hispanic")).not_to_be_checked()
        expect(page.locator("#gender-field")).to_have_value("Example gender response")
        expect(page.locator("#veteran-field")).to_have_value("Example veteran response")
        expect(page.locator("#statement")).to_be_visible()
        expect(page.locator("#question")).to_have_value("")
        expect(page.locator("#signature")).to_have_value("")
        assert page.evaluate("actions.submit") == 0
        print("PASS: real extension popup, saved settings, manual terms and OTP, delayed profile cards, "
              "voluntary choices, required questions, and manual signature and submit.", flush=True)

        page.goto(JOB)
        page.evaluate("showStep(1); document.getElementById('postal').value = '';")
        run_popup(cdp, extension_id, page, "prepare")
        expect(badge).to_contain_text("Postal Code", timeout=15000)
        assert page.evaluate("actions.next") == 0
        print("PASS: a missing contact field pauses on section 1.", flush=True)

        page.goto(JOB)
        page.evaluate("showStep(2)")
        run_popup(cdp, extension_id, page, "prepare")
        expect(badge).to_contain_text("Waiting for your saved Education and Experience records")
        page.evaluate("history.pushState(null, '', location.pathname.replace('353259', '353260'));")
        expect(badge).to_contain_text("changed jobs")
        assert page.evaluate("actions.next") == 0
        print("PASS: changing requisitions cancels the active run.", flush=True)

        page.goto(JOB)
        page.locator("#apply").evaluate("(button) => { button.disabled = true; }")
        run_popup(cdp, extension_id, page, "prepare")
        expect(badge).to_contain_text("Apply Now is unavailable", timeout=18000)
        assert page.evaluate("actions.apply") == 0
        print("PASS: an unavailable Apply Now control leaves the job untouched.", flush=True)


def live_check(chromium):
    with chrome_with_helper(chromium) as (context, cdp, extension_id):
        page = context.pages[0]
        page.goto(JOB, wait_until="domcontentloaded")
        expect(page.get_by_role("heading", name="Senior Core Infrastructure Engineer, FastConnect")).to_be_visible(
            timeout=25000,
        )
        run_popup(cdp, extension_id, page, "prepare")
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
        (live_check if args.live else local_checks)(playwright.chromium)

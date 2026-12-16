"""Run with Chrome for Testing. Intercept all job pages and use synthetic data only."""
from playwright.sync_api import expect, sync_playwright

from oracle_apply_helper_smoke import ROOT, JOB, chrome_with_helper
from workday_apply_helper_smoke import EXTENSION, POSTING

AKAMAI = "https://fa-extu-saasfaprod1.fa.ocs.oraclecloud.com/hcmUI/CandidateExperience/en/sites/CX_1/job/123/apply/section/1"
UBER = "https://jobs.uber.com/en/jobs/123/apply/"
REDDIT = "https://job-boards.greenhouse.io/reddit/jobs/123"
AIRBNB = "https://careers.airbnb.com/positions/123/"
FRAME = "https://job-boards.greenhouse.io/embed/job_app?for=airbnb&token=123"
FIELDS = """
<form id="application-form" onsubmit="window.sent=true;return false">
<h2>Voluntary Disclosures</h2>
<label>First name<input name=firstName id=first value=Existing></label>
<label>Last name<input id=last_name></label>
<label>How did you hear about us? *
<select id=source><option value="">Select One</option><option>Job Board</option><option>Other</option></select></label>
<label>Describe your work<textarea></textarea></label>
<label><input id=one type=checkbox>Contact me</label>
<label><input id=two type=checkbox>Other choice</label>
<label>Department<input id=combo role=combobox aria-controls=opts onmousedown="opts.hidden=false"></label>
<div role=listbox id=opts hidden><div role=option onclick="combo.value='Software';opts.hidden=true">Software</div></div>
<button id=tree type=button aria-label="Source" aria-haspopup=listbox aria-controls=treebox onclick="treebox.hidden=false">Select One</button>
<div id=treebox role=listbox hidden><div role=option onclick="this.hidden=true;child.hidden=false">Job Board</div>
<div id=child role=option hidden onclick="tree.textContent='LinkedIn';treebox.hidden=true">LinkedIn</div></div>
<label>Location<input id=manual role=combobox aria-controls=locations aria-expanded=false></label>
<div role=listbox id=locations hidden>
<div role=option onclick="manual.value='Seattle';locations.hidden=true;manual.setAttribute('aria-expanded','false')">Seattle</div>
</div>
<label>Signature<input id=signature></label>
<button>Submit</button></form>"""
LOGIN = """
<main><button data-automation-id=useMyLastApplication onclick="choose()">Use My Last Application</button></main>
<script>
const main=document.querySelector("main");
function choose(){
 history.pushState(null,"",location.pathname+"/apply/useMyLastApplication");
 main.innerHTML='<input type=password data-automation-id=password><button data-automation-id=createAccountSubmitButton onclick="window.created=true">Create Account</button><button data-automation-id=signInLink onclick="gate()">Sign In</button>';
}
function gate(){main.innerHTML='<button onclick="login()">Sign in with email</button>'}
function login(){
 main.innerHTML='<form onsubmit="window.attempts++;return false"><input data-automation-id=email><input type=password data-automation-id=password><button data-automation-id=signInSubmitButton>Sign In</button></form>';
}
window.attempts=0;
</script>"""


def options(context, ext):
    page = context.new_page()
    page.goto(f"chrome-extension://{ext}/options.html")
    expect(page.locator("form").first.locator("[type=submit]")).to_be_enabled()
    return page


def configure(page, workday=False):
    page.locator("[name=automatic]").check()
    page.locator("[name=lastName]").fill("Applicant")
    if workday:
        page.locator("[name=method]").select_option("useMyLastApplication")
    for question, answer, company, section in [
        ("How did you hear about us?", "LinkedIn | Job Board", "", ""),
        ("How did you hear about us?", "Other", "airbnb", "application"),
        ("Describe your work", "Test\nanswer", "", ""),
        ("Describe your work", "Never", "other", ""),
        ("Contact me", "Yes", "", ""),
        ("Department", "Software", "", ""),
        ("Location", "Seattle", "reddit", ""),
        ("Source", "Job Board > LinkedIn", "", ""),
        ("Signature", "Never", "", ""),
    ]:
        page.locator("#add").click()
        for field, text in zip(page.locator(".answer").last.locator("input,textarea").all(),
                               [question, answer, company, section]):
            field.fill(text)
    page.get_by_text("Save settings", exact=True).click()
    expect(page.get_by_role("status")).to_contain_text("Saved")


def verify(page, source="Job Board", profile=True):
    expect(page.locator("#tree")).to_have_text("LinkedIn", timeout=9500)
    expect(page.locator("#combo")).to_have_value("Software")
    expect(page.locator("#source")).to_have_value(source)
    expect(page.locator("textarea")).to_have_value("Test\nanswer")
    expect(page.locator("#one")).to_be_checked()
    expect(page.locator("#two")).not_to_be_checked()
    expect(page.locator("#first")).to_have_value("Existing")
    expect(page.locator("#last_name")).to_have_value("Applicant" if profile else "")
    expect(page.locator("#signature")).to_have_value("")
    assert not page.locator("form").evaluate("form=>form.ownerDocument.defaultView.sent")


def workday(chromium):
    with chrome_with_helper(chromium, extension_folder=EXTENSION) as (context, _, ext):
        setup = options(context, ext)
        configure(setup, True)
        setup.locator("#sites").fill(POSTING)
        setup.locator("#username").fill("user@example.test")
        setup.locator("#password").fill("test-only-password")
        setup.locator("#phrase").fill("test-only-unlock")
        setup.locator("#login-settings [type=submit]").click()
        expect(setup.locator("#login-status")).to_contain_text("Unlocked")
        assert "test-only-password" not in str(setup.evaluate("chrome.storage.local.get()"))
        setup.locator("#lock").click()
        expect(setup.locator("#login-status")).to_contain_text("Locked")
        setup.locator("#phrase").fill("test-only-unlock")
        setup.locator("#unlock").click()
        expect(setup.locator("#login-status")).to_contain_text("Unlocked")
        setup.close()
        page = context.pages[0]
        page.bring_to_front()
        page.route("**/*", lambda r: r.fulfill(content_type="text/html", body=LOGIN))
        page.goto(POSTING.replace("/Careers/", "/Another/"))
        expect(page.locator("[data-automation-id=signInLink]")).to_be_visible()
        page.wait_for_timeout(1400)
        expect(page.locator("[type=password]")).to_have_value("")
        assert not page.evaluate("window.created || attempts")
        page.goto(POSTING)
        page.wait_for_function("attempts===1", timeout=8500)
        expect(page.locator("[data-automation-id=email]")).to_have_value("user@example.test")
        expect(page.locator("[type=password]")).to_have_value("test-only-password")
        page.wait_for_timeout(1400)
        assert page.evaluate("attempts") == 1 and not page.evaluate("window.created")
        print("PASS encrypted login, lock/unlock, site isolation, account switch and single sign-in", flush=True)
        page.locator("main").evaluate("""(el, html) => {
          el.innerHTML='<h2>My Experience</h2><input type=checkbox><button>Save and Continue</button>';
          el.querySelector('button').onclick=()=>{el.innerHTML=html};
        }""", FIELDS)
        verify(page, profile=False)
        print("PASS Experience unchanged and auto-advanced, disclosures, nested options, checks, text", flush=True)


def companion(chromium, kind):
    folder = ROOT / "tools" / "generated" / f"{kind}-apply-helper"
    with chrome_with_helper(chromium, extension_folder=folder) as (context, _, ext):
        setup = options(context, ext)
        configure(setup)
        setup.close()
        page = context.pages[0]
        page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=(
            f'<iframe hidden src="{FRAME}"></iframe>' if route.request.url == AIRBNB else FIELDS)))
        if kind == "greenhouse":
            page.goto(REDDIT)
            verify(page)
            expect(page.locator("#candidate-form-helper").get_by_role("status")).to_contain_text("Open remaining")
            page.locator("#manual").evaluate("""el=>{
                el.setAttribute("aria-expanded","true");
                document.getElementById("locations").hidden=false;
            }""")
            expect(page.locator("#manual")).to_have_value("Seattle")
            page.goto(AIRBNB)
            page.wait_for_timeout(2200)
            frame = page.frame_locator("iframe")
            expect(frame.locator("#last_name")).to_have_value("")
            page.locator("iframe").evaluate("el=>el.hidden=false")
            verify(frame, "Other")
            print("PASS direct and embedded Greenhouse, ranked options and employer override", flush=True)
        else:
            for url in (AKAMAI, UBER):
                page.goto(url)
                verify(page)
            page.goto(JOB + "apply/section/1")
            page.wait_for_timeout(1900)
            expect(page.locator("#candidate-form-helper")).to_have_count(0)
            expect(page.locator("#last_name")).to_have_value("")
            print("PASS Akamai, Uber and original Oracle exclusion", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        workday(pw.chromium)
        companion(pw.chromium, "greenhouse")
        companion(pw.chromium, "candidate")

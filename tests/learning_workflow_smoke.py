"""End-to-end learning workflows with intercepted pages. --robinhood adds a public, read-only check."""
import argparse
from playwright.sync_api import expect, sync_playwright

from answer_learning_smoke import enable, edit
from form_helpers_smoke import AKAMAI, options
from oracle_apply_helper_smoke import chrome_with_helper, ROOT

UBER = "https://iaziqy.fa.ocs.oraclecloud.com/hcmUI/CandidateExperience/en/sites/UberCareers/jobs/preview/305880/apply/"
FORM = """
<main><section class="apply-flow-section">
<h2>Application Questions</h2>
<label>Source<input id=source></label>
<label>Project area<input id=project value="Databases"></label>
<label>Visa sponsorship required?<select id=visa><option value="">Select</option><option selected>No</option></select></label>
<label>Job ID<input value=98765></label>
<label>Requisition number<input value=AAAA></label>
<label>Private answer<input id=private></label>
</section></main>
"""


def import_current(page):
    # The panel uses a closed shadow root to keep answers out of the employer's DOM.
    panel = page.locator("#jobhunt-learning")
    expect(panel).to_be_visible()
    panel.click()
    panel.click(position={"x": 85, "y": 64})


# Redacted layouts from Salesforce and Akamai, using synthetic answers.
SALESFORCE = """
<main data-automation-id="applyFlowPage">
<h3>My Information</h3>
<div data-automation-id="formField-source">
<label for="source--source">How Did You Hear About Us?*</label>
<div data-automation-id="multiSelectContainer">
<div id="selection"></div>
<input type="text" id="source--source" onclick="this.dataset.automationId='searchBox';menu.hidden=false">
</div></div>
<div data-automation-id="formField-candidateIsPreviousWorker">
<fieldset><legend><label>Have you previously worked here?*</label></legend>
<input type="radio" id="a" name="previous"><label for="a">Yes</label>
<input type="radio" id="b" name="previous"><label for="b">No</label>
</fieldset></div>
<ul role="listbox" data-automation-id="selectedItemList">
<li><div role="option" data-automation-id="selectedItem"><p data-automation-id="promptOption">+1</p></div></li>
</ul>
<button data-automation-id="pageFooterNextButton">Save and Continue</button>
</main>
<div role="listbox" data-automation-id="activeListContainer" id="menu" hidden>
<div role="option" onclick="this.hidden=true;leaf.hidden=false" onmousedown="event.preventDefault()">
<div data-automation-id="promptOption">External Career Site Sources</div></div>
<div role="option" id="leaf" hidden onclick="selectSource()"><div data-automation-id="promptOption">Job Board</div></div>
</div>
<script>
function selectSource(){
 menu.hidden=true;
 selection.innerHTML='<ul role=listbox data-automation-id=selectedItemList><li data-automation-id=selectedItem role=option>Job Board</li></ul>';
}
</script>
"""

ONE_PAGE = """
<main><form class="apply-flow__content-form" onsubmit="window.sent=true;return false">
<div class="apply-flow-page apply-flow-page--one-page">
<div class="apply-flow-section" data-section-number="1"><h2>Import your profile</h2></div>
<div class="apply-flow-section" data-section-number="1"><h2>Personal Info</h2></div>
<div class="apply-flow-section" data-section-number="2"><h2>Job Application Questions</h2>
<div class="input-row"><ul role="radiogroup" class="cx-select-pills-container" aria-label="Have you worked here?">
<li role="presentation"><button type="button" role="radio" aria-checked="false"
 onclick="this.setAttribute('aria-checked','true')"><span>YES</span></button></li>
<li role="presentation"><button type="button" role="radio" aria-checked="false"
 onclick="this.setAttribute('aria-checked','true')"><span>NO</span></button></li>
</ul></div></div>
<div class="apply-flow-section" data-section-number="3"><h2>Experience</h2>
<label>Full Name<input id="fullName-8"></label><button>Submit</button></div>
</div></form></main>
"""


def signed_in_layouts(chromium):
    for kind, folder, url, layout in [
        ("workday", "workday-apply-helper",
         "https://salesforce.wd12.myworkdayjobs.com/en-US/External_Career_Site/job/Seattle/Test_JR100/apply/useMyLastApplication",
         SALESFORCE),
        ("candidate", "generated/candidate-apply-helper", AKAMAI.replace("/job/", "/jobs/preview/"), ONE_PAGE),
    ]:
        with chrome_with_helper(chromium, extension_folder=ROOT / "tools" / folder) as (ctx, _, ext):
            setup = options(ctx, ext)
            enable(setup)
            if kind == "workday":
                setup.locator("[name=referralSource]").fill("")  # Teach a category path by hand.
            setup.locator("[name=automatic]").check()
            setup.get_by_text("Save settings", exact=True).click()
            expect(setup.get_by_role("status")).to_contain_text("Saved")
            page = ctx.pages[0]
            page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=layout))
            page.bring_to_front()
            page.goto(url)
            expect(page.locator("#jobhunt-learning")).to_be_visible()
            cards = setup.locator("#learning article")
            if kind == "workday":
                expect(page.locator("#workday-apply-helper").get_by_role("status")).to_contain_text("Learning on")
                page.locator("#source--source").click()
                page.get_by_text("External Career Site Sources").click()
                expect(cards).to_have_count(0)
                page.get_by_text("Job Board").click()
                expect(cards).to_have_count(1)
                expect(cards.first).to_contain_text("my information / menu")
            else:
                expect(page.locator("#candidate-form-helper").get_by_role("status")).to_contain_text("1 Yes/No unanswered")
            no = page.get_by_role("radio", name="No", exact=False)
            no.click()
            expect(cards).to_have_count(2 if kind == "workday" else 1)
            radio = cards.filter(has_text=" / radio")
            expect(radio).to_contain_text("my information" if kind == "workday" else "section 2")
            page.reload()
            page.wait_for_timeout(1600)
            expect(no).not_to_be_checked()
            radio.get_by_text("Approve for reuse").click()
            expect(no).to_be_checked()
            if kind == "workday":
                menu = cards.filter(has_text=" / menu")
                expect(menu.locator("textarea")).to_have_value("External Career Site Sources > Job Board")
                menu.get_by_text("Approve for reuse").click()
                expect(page.locator("#selection")).to_contain_text("Job Board", timeout=8000)
                setup.locator("[name=automatic]").uncheck()
                setup.get_by_text("Save settings", exact=True).click()
                setup.wait_for_function("async () => !(await chrome.storage.local.get('settings')).settings.automatic")
                page.reload()
                expect(no).not_to_be_checked()
                page.get_by_role("button", name="Fill now").click()
                expect(page.locator("#selection")).to_contain_text("Job Board", timeout=8000)
                expect(no).to_be_checked()
                expect(page.locator("#workday-apply-helper").get_by_role("status")).to_contain_text("2 approved here")
            else:
                expect(page.locator("#fullName-8")).to_have_value("")
                assert not page.evaluate("Boolean(window.sent)")
                page.goto(UBER + "section/1")
                page.wait_for_timeout(1500)
                expect(no).not_to_be_checked()
            print("PASS", kind, "signed-in layout, learning, approval and radio reuse", flush=True)


def candidate(chromium):
    folder = ROOT / "tools/generated/candidate-apply-helper"
    with chrome_with_helper(chromium, extension_folder=folder) as (ctx, _, ext):
        setup = options(ctx, ext)
        enable(setup)
        setup.get_by_label("Automatically reuse routine answers").check()
        setup.get_by_label("Exact question to exclude").fill("Private answer")
        setup.get_by_text("Add exclusion", exact=True).click()
        expect(setup.get_by_text("Allow again")).to_be_visible()
        setup.locator("[name=automatic]").check()
        setup.get_by_text("Save settings", exact=True).click()
        expect(setup.get_by_role("status")).to_contain_text("Saved")
        page = ctx.pages[0]
        page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=FORM))
        page.bring_to_front()
        page.goto(UBER + "email")
        edit(page, "#source", "No login capture")
        cards = setup.locator("#learning article")
        expect(cards).to_have_count(0)
        page.evaluate("history.pushState({}, '', 'section/3')")
        expect(page.locator("#jobhunt-learning")).to_be_visible()
        edit(page, "#source", "Referral")
        edit(page, "#private", "Never store")
        expect(cards).to_have_count(1)
        expect(cards.first).to_contain_text("Approved / uber / section 3")
        import_current(page)
        expect(cards).to_have_count(3)
        setup.get_by_text("Approve all eligible", exact=True).click()
        expect(cards.filter(has_text="Approved")).to_have_count(2)
        expect(cards.filter(has_text="Visa")).to_contain_text("Needs individual review")
        assert "Never store" not in str(setup.evaluate("chrome.storage.local.get()"))
        cards.filter(has_text="source").get_by_text("Make global").click()
        expect(cards.filter(has_text="All employers")).to_have_count(1)
        page.goto(AKAMAI.replace("section/1", "section/3"))
        expect(page.locator("#source")).to_have_value("Referral")
        edit(page, "#source", "Other")
        expect(cards.filter(has_text="akamai")).to_have_count(1)
        page.reload()
        expect(page.locator("#source")).to_have_value("Other")
        cards.filter(has_text="All employers").get_by_text("Exclude question").click()
        expect(cards).to_have_count(2)
        page.reload()
        page.wait_for_timeout(1800)
        expect(page.locator("#source")).to_have_value("")
        edit(page, "#source", "Blocked")
        page.wait_for_timeout(500)
        expect(cards).to_have_count(2)
        print("PASS Uber preview path, import, routine answers, bulk approval, global fallback, local override, exclusion")


def robinhood(chromium):
    folder = ROOT / "tools/generated/greenhouse-apply-helper"
    with chrome_with_helper(chromium, extension_folder=folder) as (ctx, _, ext):
        setup = options(ctx, ext)
        enable(setup)
        setup.get_by_label("Automatically reuse routine answers").check()
        page = ctx.pages[0]
        page.bring_to_front()
        page.goto("https://job-boards.greenhouse.io/robinhood/jobs/8469242", wait_until="domcontentloaded")
        page.locator("#first_name").wait_for(timeout=10000)
        expect(page.locator("#jobhunt-learning")).to_be_visible()
        # The server-rendered form appears before Greenhouse binds its menu events.
        menu = page.locator("#question_71546899")
        expect(menu).to_have_attribute("aria-expanded", "false")
        page.wait_for_load_state("load", timeout=18000)
        expect(page.get_by_text("Apply for this job", exact=True).first).to_be_visible(timeout=12000)
        menu.click()
        expect(menu).to_have_attribute("aria-expanded", "true")
        menu.press("Escape")
        expect(menu).to_have_attribute("aria-expanded", "false")
        ctx.set_offline(True)
        page.route("**/*", lambda route: route.abort())
        page.set_default_timeout(5000)
        edit(page, "#question_71546898", "Test board")
        page.locator("#question_71546899").click()
        page.locator("[role=option]:visible").last.click()
        job_code = page.locator("#question_71546908")
        if job_code.get_attribute("role") == "combobox":
            job_code.click()
            page.locator("[role=option]:visible").first.click()
        else:
            edit(page, "#question_71546908", "10035097")
        cards = setup.locator("#learning article")
        expect(cards).to_have_count(2)
        expect(cards.filter(has_text="hear about")).to_contain_text("Approved")
        expect(cards.filter(has_text="used robinhood")).to_contain_text("Needs review")
        setup.once("dialog", lambda dialog: dialog.accept())
        setup.get_by_text("Clear learned answers", exact=True).click()
        expect(cards).to_have_count(0)
        page.bring_to_front()
        import_current(page)
        expect(cards).to_have_count(2)
        assert "10035097" not in str(setup.evaluate("chrome.storage.local.get()"))
        setup.get_by_text("Approve all eligible", exact=True).click()
        expect(cards.filter(has_text="Approved")).to_have_count(2)
        cards.filter(has_text="hear about").get_by_text("Make global").click()
        expect(cards.filter(has_text="All employers")).to_have_count(1)
        cards.filter(has_text="All employers").get_by_text("Exclude question").click()
        expect(cards).to_have_count(1)
        # Clear the answer after approval. The helper must open the empty React
        # dropdown itself, without any click on that input from the test.
        control = page.locator(".select__control").filter(has=menu)
        menu.press("Backspace")
        expect(control).not_to_contain_text("No")
        # Stop editing so the helper can run without interrupting an open menu.
        menu.press("Escape")
        menu.blur()
        expect(menu).to_have_attribute("aria-expanded", "false")
        setup.locator("[name=automatic]").check()
        setup.get_by_text("Save settings", exact=True).click()
        expect(control).to_contain_text("No", timeout=12000)
        print("PASS disconnected Robinhood application, dropdown filled automatically, job code skipped, no submission")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--robinhood", action="store_true")
    args = parser.parse_args()
    with sync_playwright() as pw:
        signed_in_layouts(pw.chromium)
        candidate(pw.chromium)
        if args.robinhood:
            robinhood(pw.chromium)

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
        page.locator("#question_71546908").click()
        page.locator("[role=option]:visible").first.click()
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
        print("PASS disconnected Robinhood application, job code skipped, no submission")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--robinhood", action="store_true")
    args = parser.parse_args()
    with sync_playwright() as pw:
        candidate(pw.chromium)
        if args.robinhood:
            robinhood(pw.chromium)

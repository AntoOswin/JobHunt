"""Intercepted Chrome tests. No network requests or applicant data are needed."""
from playwright.sync_api import expect, sync_playwright

from form_helpers_smoke import AKAMAI, REDDIT, UBER, options
from oracle_apply_helper_smoke import FIXTURE, JOB, ROOT, chrome_with_helper, trigger_action
from workday_apply_helper_smoke import POSTING

FORM = """
<main><form id=application-form>
<h2>Application Questions</h2>
<label>Favorite language?<textarea id=language></textarea></label>
<label>Source<select id=source><option value="">Select</option><option>Referral</option><option>Other</option></select></label>
<fieldset><legend>Preferred location?</legend>
<label><input type=radio name=location id=remote>Remote</label>
<label><input type=radio name=location>Hybrid</label></fieldset>
<label><input id=notify type=checkbox>Notify me</label>
<button type=button id=team aria-label=Team aria-controls=teams aria-haspopup=listbox
 onclick="teams.hidden=false">Select One</button>
<div id=teams role=listbox hidden><div role=option onclick="team.innerText='Tools';teams.hidden=true">Tools</div></div>
<label>Signature<input id=signature></label>
<div id=login hidden><label>Verification Code<input id=code autocomplete=one-time-code></label>
<label>Secret<input id=password type=password></label></div>
<label>Untouched<input id=prefill value=already></label>
<label>Injected<input id=injected></label>
</form></main>
"""
JOBS = {
    "workday": (POSTING + "/apply/applyManually", POSTING.replace("sample.", "another.") + "/apply/applyManually"),
    "greenhouse": (REDDIT, REDDIT.replace("reddit", "other")),
    "candidate": (AKAMAI, UBER),
}


def edit(page, selector, value):
    field = page.locator(selector)
    field.fill(value)
    field.blur()


def enable(setup):
    toggle = setup.get_by_label("Learning Mode")
    expect(toggle).to_be_enabled()
    expect(toggle).not_to_be_checked()
    toggle.check()
    setup.wait_for_function("async () => (await chrome.storage.local.get('learning')).learning === true")


def approve(setup, count):
    for left in range(count, 0, -1):
        buttons = setup.get_by_role("button", name="Approve for reuse")
        expect(buttons).to_have_count(left)
        buttons.first.click()
    expect(setup.locator("#learning small").filter(has_text="Approved")).to_have_count(count)


def check(chromium, kind):
    folder = ROOT / "tools"
    if kind != "workday":
        folder /= "generated"
    with chrome_with_helper(chromium, extension_folder=folder / f"{kind}-apply-helper") as (ctx, _, ext):
        setup = options(ctx, ext)
        page = ctx.pages[0]
        page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=FORM))
        url, other = JOBS[kind]
        page.goto(url)
        edit(page, "#language", "Disabled")
        cards = setup.locator("#learning article")
        expect(cards).to_have_count(0)
        enable(setup)
        page.reload()
        edit(page, "#language", "Python\nand Java")
        page.locator("#source").press("ArrowDown")
        page.locator("#remote").check()
        page.locator("#notify").check()
        page.locator("#team").click()
        page.get_by_role("option", name="Tools").click()
        expect(cards).to_have_count(5)
        edit(page, "#signature", "excluded")
        page.locator("#login").evaluate("el => el.hidden = false")
        for selector in ("#password", "#code", "#language"):
            edit(page, selector, "excluded")
        page.locator("#login").evaluate("el => el.hidden = true")
        page.evaluate("""() => {
            injected.value = "excluded";
            injected.dispatchEvent(new Event("change", {bubbles:true}));
        }""")
        expect(cards).to_have_count(5)
        assert "excluded" not in str(setup.evaluate("chrome.storage.local.get()"))
        expect(setup.locator("#learning")).to_contain_text("Referral · Other")
        setup.locator("[name=automatic]").check()
        setup.get_by_text("Save settings", exact=True).click()
        expect(setup.get_by_role("status")).to_contain_text("Saved")
        page.reload()
        page.wait_for_timeout(2600)
        expect(page.locator("#language")).to_have_value("")
        approve(setup, 5)
        page.goto(other)
        page.wait_for_timeout(2600)
        expect(page.locator("#language")).to_have_value("")
        page.goto(url)
        expect(page.locator("#language")).to_have_value("Python\nand Java")
        expect(page.locator("#source")).to_have_value("Referral")
        expect(page.locator("#notify")).to_be_checked()
        expect(page.locator("#remote")).to_be_checked()
        expect(page.locator("#team")).to_have_text("Tools")
        expect(setup.locator("#learning small").filter(has_text="Approved")).to_have_count(5)
        edit(page, "#language", "New answer")
        expect(setup.locator("#learning small").filter(has_text="Needs review")).to_have_count(1)
        expect(cards).to_have_count(5)
        expect(cards.first.locator("textarea")).to_have_value("New answer")
        cards.first.get_by_text("Delete", exact=True).click()
        expect(cards).to_have_count(4)
        setup.get_by_label("Learning Mode").uncheck()
        page.reload()
        edit(page, "#language", "Paused")
        page.wait_for_timeout(2600)
        expect(page.locator("#notify")).not_to_be_checked()
        expect(cards).to_have_count(4)
        setup.once("dialog", lambda d: d.accept())
        setup.get_by_text("Clear learned answers", exact=True).click()
        expect(cards).to_have_count(0)
        print("PASS", kind, "capture, isolation, approval, reuse, corrections, pause and delete", flush=True)


def oracle(chromium):
    with chrome_with_helper(chromium, preauthorize_auto=True) as (ctx, cdp, ext):
        setup = options(ctx, ext)
        enable(setup)
        page = ctx.pages[0]
        page.route("**/*", lambda route: route.fulfill(path=FIXTURE))
        for first in (True, False):
            page.goto(JOB)
            page.evaluate("""() => {
                showStep(3);
                document.querySelector('#unanswered button').onclick = e => e.target.setAttribute('aria-checked','true');
            }""")
            answer = page.locator("#unanswered button")
            if first:
                answer.click()
                edit(page, "#signature", "Excluded")
                page.locator("#race-2").check()
                expect(setup.locator("#learning article")).to_have_count(1)
                approve(setup, 1)
            else:
                trigger_action(cdp, ext, page)
                expect(answer).to_have_attribute("aria-checked", "true")
                expect(page.locator("#signature")).to_have_value("")
                expect(page.locator("#race-2")).not_to_be_checked()
                assert page.evaluate("actions.submit") == 0
        print("PASS Oracle approval and reuse inside Application Questions only", flush=True)


if __name__ == "__main__":
    with sync_playwright() as pw:
        for platform in JOBS:
            check(pw.chromium, platform)
        oracle(pw.chromium)

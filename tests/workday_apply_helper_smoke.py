"""Exercise Workday Apply Helper in a temporary Chrome profile with intercepted job pages."""

from playwright.sync_api import expect, sync_playwright

from oracle_apply_helper_smoke import ROOT, chrome_with_helper, trigger_action


EXTENSION = ROOT / "tools" / "workday-apply-helper"
POSTING = "https://sample.wd5.myworkdayjobs.com/en-US/Careers/job/Seattle/Engineer_R100"
RECRUITING = "https://wd1.myworkdaysite.com/recruiting/example/Jobs/job/Remote/Developer_R200"
FIXTURE = ROOT / "tests" / "fixtures" / "workday_apply_helper.html"


def configure(context, extension_id, auto):
    options = context.new_page()
    options.goto(f"chrome-extension://{extension_id}/options.html")
    save = options.get_by_role("button", name="Save settings")
    expect(save).to_be_enabled()
    options.get_by_role("combobox").select_option("applyManually")
    options.get_by_label("Auto mode", exact=False).set_checked(auto)
    options.get_by_label("Save and continue", exact=False).check()
    options.get_by_label("First name").fill("Example")
    options.get_by_label("Last name").fill("Applicant")
    options.get_by_label("Email address").fill("example@example.test")
    options.get_by_label("State or province").fill("Washington")
    if not auto:
        options.get_by_role("button", name="Add answer").click()
        options.get_by_label("Question", exact=True).fill("Preferred language?")
        options.get_by_label("Answer", exact=True).fill("English")
        options.get_by_role("button", name="Add answer").click()
        options.get_by_label("Question", exact=True).last.fill("Contact preference?")
        options.get_by_label("Answer", exact=True).last.fill("Email")
    save.click()
    expect(options.get_by_role("status")).to_contain_text("Saved")
    options.close()


def check(chromium):
    with chrome_with_helper(chromium, extension_folder=EXTENSION) as (context, cdp, extension_id):
        configure(context, extension_id, auto=False)
        page = context.pages[0]
        page.route("**/*", lambda route: route.fulfill(path=FIXTURE))
        page.goto(POSTING)
        badge = page.locator("#workday-apply-helper").get_by_role("status")
        trigger_action(cdp, extension_id, page)
        expect(badge).to_contain_text("Sign in")
        expect(page.locator("#login-email")).to_have_value("")
        page.get_by_text("Finish test login").click()
        expect(page.locator("#first")).to_have_value("Example")
        expect(page.locator("#last")).to_have_value("Existing")
        expect(page.locator("#region")).to_have_text("Washington")
        expect(badge).to_contain_text("postal code")
        page.locator("#postal").fill("98101")
        expect(page.locator("#question")).to_have_value("English", timeout=9000)
        expect(page.locator("#other")).to_have_value("")
        expect(page.locator("#mail")).to_be_checked()
        assert page.evaluate("advances") == 2
        page.get_by_role("button", name="Save and Continue").click()
        expect(badge).to_contain_text("Review your application")
        assert page.evaluate("submits") == 0
        print("PASS toolbar, sign-in pause, existing data, dropdown, required fields, two steps, exact answers and review")

        page.goto(POSTING + "/apply/applyManually")
        expect(page.locator("#first")).to_have_value("")
        configure(context, extension_id, auto=True)
        page.goto(RECRUITING + "/apply/applyManually")
        expect(page.locator("#first")).to_have_value("Example")
        page.get_by_role("button", name="Stop", exact=True).click()
        page.locator("#first").fill("")
        page.wait_for_timeout(1300)
        expect(page.locator("#first")).to_have_value("")
        expect(badge).to_have_count(0)
        page.goto(POSTING.replace("sample.wd5", "example.wd12") + "/apply/applyManually")
        expect(page.locator("#first")).to_have_value("Example")
        page.goto(POSTING.replace("myworkdayjobs.com", "myworkdayjobs.com.example.test") + "/apply/applyManually")
        page.wait_for_timeout(1200)
        expect(page.locator("#first")).to_have_value("")
        expect(badge).to_have_count(0)
        print("PASS automatic fill across two Workday domain families, Stop and lookalike exclusion")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        check(playwright.chromium)

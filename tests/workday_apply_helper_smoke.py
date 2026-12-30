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


# All pages are intercepted. A dummy counter stands in for a real application.
AUTO_FORM = """
<main data-automation-id="applyFlowPage">
  <h2 data-automation-id="pageHeaderTitle">My Information</h2>
  <div id="fields">
    <div data-automation-id="formField-source">
      <label for="source--source">How Did You Hear About Us?*</label>
      <div data-automation-id="multiSelectContainer">
        <div id="chips" data-automation-id="selectedItemList"></div>
        <input required id="source--source" role="combobox" aria-controls="choices" placeholder="Search">
        <div role="listbox" id="choices" hidden></div>
      </div>
    </div>
  </div>
  <button data-automation-id="pageFooterNextButton" id="next">Save and Continue</button>
</main>
<script>
const source = document.querySelector('input'), title = document.querySelector('h2');
window.trace = [];
source.onclick = () => {
  choices.hidden = false;
  choices.innerHTML = '<div role="option" aria-haspopup="true">Job Board</div>';
};
if (location.search === "?open") {
  source.focus();
  source.click();
}
source.oninput = () => {
  if (source.value !== "link") return;
  trace.push("typed");
  setTimeout(() => {
    choices.innerHTML = '<div role="option">LinkedIn - American Corporate Partners</div>' +
      (location.search === "?other" ? "" : '<div role="option"><span data-automation-id="promptOption">LinkedIn</span></div>');
  }, 850);
};
choices.onclick = e => {
  trace.push(e.target.innerText);
  chips.innerHTML = '<div data-automation-id="selectedItem">' + e.target.innerText + '</div>';
  source.value = "";
  source.required = false;
  choices.hidden = true;
};
function step(name, content) {
  title.innerText = name;
  fields.innerHTML = content;
  if (name.startsWith("Review")) next.innerText = "Submit";
}
if (location.search === "?review") step("Review", "");
if (location.search === "?terms") step("Review and Submit",
  '<section><h3>Terms and Conditions</h3><label><input id="accept" type="checkbox" required>I Accept</label></section>' +
  '<label><input type="checkbox" id="other">I Accept</label><div role="alert" id="error" hidden>Invalid</div>');
next.onclick = () => {
  trace.push(title.innerText);
  switch (title.innerText) {
    case "My Information": step("My Experience", "Saved experience"); break;
    case "My Experience": step("Application Questions", '<div data-automation-id="formField-question"><label>Answer*<input id="answer"></label></div>'); break;
    case "Application Questions":
      step("Voluntary Disclosures", '<label><input id="terms" required type="checkbox">Yes, I understand and acknowledge the terms and conditions.*</label>' +
        '<label><input id="marketing" type="checkbox">I agree to marketing terms and conditions.</label>');
      break;
    case "Voluntary Disclosures":
      trace.push(document.querySelector("#terms").checked, document.querySelector("#marketing").checked);
      step("Review", "");
  }
};
</script>
"""


def auto_workflow(chromium):
    with chrome_with_helper(chromium, extension_folder=EXTENSION) as (context, cdp, extension_id):
        configure(context, extension_id, auto=True)
        page = context.pages[0]
        page.route("**/*", lambda route: route.fulfill(content_type="text/html", body=AUTO_FORM))
        url = POSTING + "/apply/applyManually"
        badge = page.locator("#workday-apply-helper").get_by_role("status")
        page.goto(url)
        expect(badge).to_contain_text("Complete these fields", timeout=16000)
        page.wait_for_timeout(2400)
        assert page.evaluate("trace") == ["typed", "LinkedIn", "My Information", "My Experience"]
        page.locator("#answer").fill("Example")
        expect(badge).to_contain_text("Submit clicked", timeout=16000)
        page.wait_for_timeout(2100)
        assert page.evaluate("trace.slice(4)") == ["Application Questions", "Voluntary Disclosures", True, False, "Review"]
        page.goto(url + "?review")
        expect(badge).to_contain_text("already attempted", timeout=6000)
        assert page.evaluate("trace") == []
        page.goto(url + "?open")
        expect(page.locator("#chips")).to_have_text("LinkedIn", timeout=6000)
        assert page.evaluate("trace") == ["typed", "LinkedIn"]
        page.goto(url + "?other")
        expect(badge).to_contain_text("Select How Did You Hear", timeout=8500)
        assert page.evaluate("trace") == ["typed"]
        page.goto(RECRUITING + "/apply/applyManually?terms")
        expect(page.locator("#accept")).to_be_checked()
        expect(page.locator("#other")).not_to_be_checked()
        page.evaluate("document.querySelector('#error').hidden = false")
        page.wait_for_timeout(2700)
        assert page.evaluate("trace") == []
        page.evaluate("document.querySelector('#error').hidden = true")
        expect(badge).to_contain_text("Submit clicked", timeout=6000)
        assert page.evaluate("trace") == ["Review and Submit"]
        configure(context, extension_id, auto=False)
        page.goto(url + "?terms")
        trigger_action(cdp, extension_id, page)
        expect(badge).to_contain_text("Complete these fields")
        expect(page.locator("#accept")).not_to_be_checked()
        assert page.evaluate("trace") == []
        print("PASS typed source, exact option, required fields, terms, automatic steps and one Submit per job")


if __name__ == "__main__":
    with sync_playwright() as playwright:
        check(playwright.chromium)
        auto_workflow(playwright.chromium)

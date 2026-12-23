(() => {
  if (globalThis.oracleApplyHelperInstalled) return;
  globalThis.oracleApplyHelperInstalled = true;

  const navigation = ".apply-flow-pagination";
  const sectionSelector = ".apply-flow-section";
  const signatureSelector = ".apply-flow-block--apply-flow-e-signature";
  const loadingSelector = '[aria-busy="true"], [role="progressbar"], .app-loading-spinner';
  const fieldSelector = "input, select, textarea";
  const wait = { page: 15000, fields: 12000, profile: 30000, verification: 240000, options: 6000 };
  let activeRun;
  let lastRunId;
  let notice;

  const normalize = (text) => (text ?? "").replace(/\s+/g, " ").trim().toLowerCase();

  function visible(element) {
    if (!element?.isConnected || element.closest('[hidden], [aria-hidden="true"], [inert], .oj-helper-hidden')) return false;
    const style = getComputedStyle(element);
    return element.getClientRects().length > 0 && !["hidden", "collapse"].includes(style.visibility);
  }

  function findAll(scope, selector) {
    return [...scope.querySelectorAll(selector)].filter(visible);
  }

  function unique(elements) {
    return elements.length === 1 ? elements[0] : null;
  }

  function available(element) {
    return visible(element) && !element.matches(':disabled, [aria-disabled="true"]');
  }

  function namedButton(scope, name, selector = 'button, [role="button"]') {
    return unique(findAll(scope, selector).filter((button) =>
      normalize(button.textContent) === normalize(name) || normalize(button.getAttribute("aria-label")) === normalize(name)));
  }

  function block(name) {
    const title = unique(findAll(document, ".apply-flow-block__title")
      .filter((heading) => normalize(heading.textContent) === normalize(name)));
    return title?.closest(".apply-flow-block") ?? null;
  }

  function sectionNumber() {
    const marker = unique(findAll(document, ".apply-flow-navigation-pages__link--current"));
    const value = marker?.textContent.trim();
    return ["1", "2", "3"].includes(value) ? Number(value) : 0;
  }

  globalThis.oracleVerifiedFirstSection = () => sectionNumber() === 1 && Boolean(block("Contact Information"));

  function checkJob(run) {
    if (run.controller.signal.aborted) throw new Error("Stopped. Use the toolbar to continue.");
    const job = oracleJob(location.href);
    if (job?.id !== run.jobId || job.origin !== run.origin) {
      throw new Error("The Oracle tab changed jobs. Start again on the intended requisition.");
    }
    return job;
  }

  async function until(run, predicate, timeout) {
    const stopAt = performance.now() + timeout;
    do {
      checkJob(run);
      const result = predicate();
      if (result) return result;
      if (performance.now() >= stopAt) return null;
      await new Promise((resolve) => setTimeout(resolve, 150));
    } while (true);
  }

  function click(run, element) {
    checkJob(run);
    if (!available(element)) throw new Error("An Oracle control changed. Review this page and try again.");
    element.click();
  }

  function showStatus(message, run = null, { details = [], options = false } = {}) {
    if (!notice?.host.isConnected) {
      const host = document.createElement("div");
      host.id = "oracle-apply-helper-notice";
      const shadow = host.attachShadow({ mode: "open" });
      shadow.innerHTML = '<style>:host{all:initial;position:fixed;top:12px;right:12px;z-index:2147483647;pointer-events:none;width:min(350px,calc(100vw - 24px));font:14px/1.4 system-ui,sans-serif;color:#182530}.box{background:#fff;border:1px solid #8798a6;border-radius:8px;padding:11px;box-shadow:0 3px 12px #17252d30}strong{display:block;margin-bottom:4px}p{margin:0 0 8px}ul{margin:0 0 8px;padding-left:20px}button{font:inherit;cursor:pointer;pointer-events:auto}</style><div class="box"><strong>Oracle Apply Helper</strong><div role="status"><p></p><ul hidden></ul></div><button type="button"></button> <button type="button" hidden>Applicant settings</button></div>';
      notice = {
        host, text: shadow.querySelector("p"), details: shadow.querySelector("ul"),
        button: shadow.querySelector("button"), options: shadow.querySelector("button:last-child"),
      };
      notice.options.onclick = () => chrome.runtime.sendMessage({ command: "options" });
      document.body.append(host);
    }
    notice.text.textContent = message;
    notice.details.hidden = details.length === 0;
    notice.details.replaceChildren(...details.map((detail) => {
      const item = document.createElement("li");
      item.textContent = detail;
      return item;
    }));
    notice.options.hidden = !options;
    notice.button.textContent = run ? "Stop" : "Dismiss";
    notice.button.onclick = () => {
      if (run) run.controller.abort();
      else notice.host.remove();
    };
  }

  function displayName(field) {
    const label = [...field.labels ?? []].find(visible);
    const group = field.closest(".input-row, fieldset");
    return (label?.textContent || field.getAttribute("aria-label") ||
      group?.querySelector("label, legend")?.textContent || "required field").replace(/\s*\*\s*$/, "").trim();
  }

  function shortQuestion(label) {
    const text = label.textContent.replace(/\s*\*\s*$/, "").replace(/\s+/g, " ").trim();
    const end = text.indexOf("?");
    return (end >= 0 ? text.slice(0, end + 1) : text) || "required field";
  }

  function fieldShown(field) {
    return visible(field) || (field.type === "checkbox" || field.type === "radio") &&
      [...field.labels ?? []].some(visible);
  }

  function missingFields(section, excludeSignature = false) {
    const fields = new Set(section.querySelectorAll(
      'input[required], select[required], textarea[required], input[aria-required="true"], ' +
      'select[aria-required="true"], textarea[aria-required="true"], [aria-invalid="true"]'));
    const missing = [];
    for (const label of findAll(section, ".input-row__label--required")) {
      if (excludeSignature && label.closest(signatureSelector)) continue;
      const group = label.closest(".input-row, fieldset");
      const radios = group?.querySelector('[role="radiogroup"]');
      if (radios) {
        if (!findAll(radios, '[role="radio"][aria-checked="true"]').length) missing.push(shortQuestion(label));
        continue;
      }
      const control = label.control || group?.querySelector(fieldSelector);
      if (control) fields.add(control);
      else missing.push(shortQuestion(label));
    }

    for (const field of fields) {
      if (!fieldShown(field) || field.matches(':disabled, input[type="hidden"]')) continue;
      if (excludeSignature && field.closest(signatureSelector)) continue;
      if (field.matches('[aria-invalid="true"]')) {
        missing.push(displayName(field));
        continue;
      }
      if (!field.matches(fieldSelector)) {
        missing.push(displayName(field));
        continue;
      }

      let filled;
      if (field.type === "radio" && field.name) {
        filled = [...document.getElementsByName(field.name)].some(
          (option) => section.contains(option) && fieldShown(option) && option.checked);
      } else if (field.type === "checkbox" || field.type === "radio") {
        filled = field.checked;
      } else {
        filled = (Boolean(field.value?.trim()) || confirmedPicker(field)) && !field.validity?.typeMismatch;
      }
      if (!filled) missing.push(displayName(field));
    }
    return [...new Set(missing)];
  }

  function profileSection() {
    const education = block("Education");
    const experience = block("Experience");
    const section = education?.closest(sectionSelector);
    if (!section || experience?.closest(sectionSelector) !== section) return null;
    const hasSavedCard = (group) => findAll(group, ".apply-flow-profile-item-tile__summary").some(
      (tile) => !tile.closest(".apply-flow-profile-item-tile__new-tile") && normalize(tile.textContent));
    if (!hasSavedCard(education) || !hasSavedCard(experience)) return null;
    return section;
  }

  function nextButton() {
    const nav = unique(findAll(document, navigation));
    return nav ? namedButton(nav, "Next") : null;
  }

  async function advance(run, step, getSection, timeout, pendingMessage) {
    let missing = [];
    let expectedSectionSeen = false;
    const next = await until(run, () => {
      if (sectionNumber() !== step) return null;
      const section = getSection();
      if (!section) return null;
      expectedSectionSeen = true;
      missing = missingFields(section);
      if (missing.length || section.matches(loadingSelector) || findAll(section, loadingSelector).length) return null;
      const button = nextButton();
      return available(button) && button;
    }, timeout);
    if (!next) {
      if (missing.length) throw new Error("Section " + step + " needs " + missing.join(", ") + " before it can advance.");
      throw new Error(expectedSectionSeen ? "Section " + step + " is still loading or Next is unavailable." : pendingMessage);
    }
    click(run, next);
    const changed = await until(run, () => sectionNumber() === step + 1, wait.page);
    if (!changed) {
      const section = getSection();
      const problems = section ? missingFields(section) : [];
      throw new Error(problems.length ? "Section " + step + " needs " + problems.join(", ") + " before it can advance." :
        "Oracle stayed on section " + step + ". Review any message on the page and continue from there.");
    }
  }

  function guidanceButton() {
    const dialog = unique(findAll(document, "dialog#ce-application-guidance[open]"));
    if (!dialog || normalize(dialog.querySelector("#ce-guidance-title")?.textContent) !== "before you apply") return null;
    const ok = namedButton(dialog, "OK", "footer button");
    return available(ok) ? ok : null;
  }

  globalThis.oracleGuidanceButton = guidanceButton;

  async function beginApplication(run) {
    const startingJob = checkJob(run);
    if (startingJob.applying || sectionNumber()) return;
    showStatus("Looking for Apply Now on requisition " + run.jobId + ".", run);
    const alreadyOpen = guidanceButton();
    const apply = alreadyOpen || await until(run, () => {
      const button = namedButton(document, "Apply Now", "button.apply-now-button--apply-now");
      return available(button) && button;
    }, wait.page);
    if (!apply) throw new Error("Apply Now is unavailable for this requisition.");
    click(run, apply);
    let acknowledged = Boolean(alreadyOpen);
    const opened = await until(run, () => {
      if (oracleJob(location.href)?.applying || sectionNumber()) return true;
      const ok = guidanceButton();
      if (ok && !acknowledged) {
        acknowledged = true;
        click(run, ok);
      }
      return false;
    }, wait.page);
    if (!opened) {
      throw new Error("Oracle did not open the application. Check the page and start again.");
    }
  }

  function emailField() {
    if (!oracleJob(location.href)?.emailScreen) return null;
    return unique(findAll(document, 'input[type="email"][name="primary-email"], input[type="email"][autocomplete="email"]')
      .filter((field) => [...field.labels ?? []].some((label) => normalize(label.textContent) === "email address")));
  }

  globalThis.oracleEmailReady = () => Boolean(emailField());

  function verificationPrompt() {
    return visible(document.getElementById("pin-code-1")) && Boolean(namedButton(document, "Verify"));
  }

  function emailActions(field) {
    if (emailField() !== field || !field.form) return null;
    const checkbox = field.form.querySelector('input[type="checkbox"]#legal-disclaimer-checkbox');
    const label = checkbox && unique([...checkbox.labels].filter((item) =>
      visible(item) && normalize(item.textContent) === "i agree with the terms and conditions"));
    const next = namedButton(field.form, "Next", 'button[type="submit"].apply-flow-pagination__button');
    return checkbox && !checkbox.disabled && label && next ? { checkbox, label, next } : null;
  }

  async function requestVerificationCode(run, field, email) {
    if (!email || !available(field) || !field.validity.valid || normalize(field.value) !== normalize(email)) {
      throw new Error("Check the saved email address or continue from Oracle’s email screen.");
    }
    if (!await until(run, () => emailActions(field), wait.fields)) {
      throw new Error("Oracle’s terms checkbox or email Next button could not be identified. Continue on Oracle.");
    }

    const reserved = await chrome.runtime.sendMessage({ command: "reserve-code", runId: run.runId, email });
    checkJob(run);
    const actions = emailActions(field);
    if (!reserved || !actions || normalize(field.value) !== normalize(email)) {
      throw new Error("Auto mode could not request a code. Check whether Oracle sent one or continue on Oracle.");
    }
    if (!actions.checkbox.checked) click(run, actions.label);
    const next = await until(run, () => {
      const current = emailActions(field);
      return current?.checkbox.checked && normalize(field.value) === normalize(email) &&
        available(current.next) && current.next;
    }, wait.fields);
    if (!next) throw new Error("Oracle did not enable Next after the terms were checked. Review the email screen.");
    click(run, next);
    if (!await until(run, () => !emailField(), wait.page)) {
      throw new Error("Oracle stayed on the email screen after Next. Review the page before requesting another code.");
    }
  }

  function setInputValue(field, value) {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(field, value);
    field.dispatchEvent(new Event("input", { bubbles: true }));
    field.dispatchEvent(new Event("change", { bubbles: true }));
  }

  function fillEmail(run, field, email) {
    checkJob(run);
    if (field.value && normalize(field.value) !== normalize(email)) {
      throw new Error("Oracle shows a different email from this Chrome profile’s helper settings. Review the email on the page.");
    }
    if (field.value || !email || !available(field)) return;
    setInputValue(field, email);
  }

  async function prepare(run, settings) {
    await beginApplication(run);
    if (!sectionNumber()) {
      let codeRequested = run.codeRequested;
      const ready = await until(run, () => sectionNumber() || emailField() || verificationPrompt(), wait.page);
      if (ready instanceof HTMLInputElement) {
        const email = (settings.email ?? "").trim();
        if (email) fillEmail(run, ready, email);
        if (settings.autoMode && settings.autoRequestCode && !run.codeRequested) {
          showStatus("Checking Oracle’s terms checkbox and requesting the verification code.", run);
          await requestVerificationCode(run, ready, email);
          codeRequested = true;
        }
      }
      if (!sectionNumber()) {
        showStatus(codeRequested || verificationPrompt() ? "Enter the code from Oracle and click Verify to continue." :
          "Complete Oracle’s email, terms and verification steps. Click Verify to continue.", run);
        if (!await until(run, sectionNumber, wait.verification)) {
          throw new Error("Click the Oracle Apply Helper icon after verifying your email.");
        }
      }
    }

    if (sectionNumber() === 1) {
      showStatus("Checking your contact and address fields.", run);
      await advance(run, 1, () => block("Contact Information")?.closest(sectionSelector), wait.fields,
        "Oracle’s contact section could not be recognized.");
    }
    if (sectionNumber() === 2) {
      showStatus("Waiting for your saved Education and Experience records.", run);
      await advance(run, 2, profileSection, wait.profile,
        "Education or Experience did not show a saved record. Review the section and continue when ready.");
    }
    if (!await until(run, () => sectionNumber() === 3 && block("E-Signature"), wait.page)) {
      throw new Error("Oracle’s review section could not be recognized.");
    }
    await review(run, settings);
  }

  function labelledControl(scope, name) {
    const label = scope && unique(findAll(scope, "label")
      .filter((item) => normalize(item.textContent.replace(/\s*\*\s*$/, "")) === normalize(name)));
    if (!label?.control) throw new Error("Oracle’s " + name + " control could not be found. Review section 3 manually.");
    return { label, field: label.control };
  }

  function setCheckbox(run, scope, name, checked) {
    const { label, field } = labelledControl(scope, name);
    if (field.type !== "checkbox" || field.disabled) throw new Error("Review the " + name + " checkbox on Oracle.");
    if (field.checked !== checked) click(run, label);
    if (field.checked !== checked) throw new Error("Oracle did not retain the " + name + " selection.");
  }

  async function chooseOption(run, field, name, value) {
    if (normalize(field.value) === normalize(value) &&
        !field.matches('[aria-invalid=true],[aria-expanded=true]') && !field.closest(".input-row--invalid")) return;
    const container = field.closest(".input-field-container");
    const open = container?.querySelector("button.icon-dropdown-arrow");
    if (!available(open)) throw new Error("Open the " + name + " dropdown on Oracle and review the available options.");

    if (field.getAttribute("aria-expanded") !== "true") click(run, open);
    const option = await until(run, () => {
      const list = document.getElementById(field.getAttribute("aria-controls") || "");
      if (!visible(list)) return null;
      const items = findAll(list, '[role="option"], [role="row"], [role="gridcell"]')
        .filter((item) => normalize(item.textContent) === normalize(value));
      return unique(items.filter((item) => !items.some((other) => item !== other && item.contains(other))));
    }, wait.options);
    if (!option) throw new Error("The saved " + name + " option was not available. Review the dropdown on Oracle.");
    click(run, option);
    if (name === "Gender") confirmed.set(field, value);
    if (!await until(run, () => normalize(field.value) === normalize(value) || confirmedPicker(field), wait.options)) {
      throw new Error("Oracle did not confirm the selected " + name + " option. Verify the field before continuing.");
    }
  }

  // Oracle can clear the searchable text on blur while keeping the option.
  // Only trust the filled row + reset button after observing the exact choice.
  const confirmed = new WeakMap();
  function confirmedPicker(field) {
    const value = confirmed.get(field);
    if (!value || field.matches('[aria-invalid=true],[aria-expanded=true]') ||
        field.closest(".input-row--invalid")) return false;
    if (field.value.trim()) return normalize(field.value) === normalize(value);
    const row = field.closest(".input-row--filled");
    return !!row && visible(row.querySelector("button.icon-clear"));
  }

  async function retainGender(run, value) {
    const current = () => labelledControl(block("Diversity Information"), "Gender").field;
    for (let attempt = 0; attempt < 2; attempt++) {
      checkJob(run);
      const field = current();
      if (field.value.trim() && normalize(field.value) !== normalize(value))
        throw new Error("The existing Gender choice differs from your settings. Review it in Oracle.");
      await chooseOption(run, field, "Gender", value);
      confirmed.set(field, value);
      // Let Oracle finish closing its own menu. Forcing blur here can cancel selection.
      let since = 0;
      if (await until(run, () => {
        const input = current();
        if (!confirmedPicker(input)) {
          since = 0;
          return false;
        }
        since ||= Date.now();
        return Date.now() - since >= 450;
      }, 2400)) return;
    }
    throw new Error("Oracle could not confirm Gender. Check the selected option and any validation message.");
  }

  async function setDisability(run, value) {
    const scope = block("Disability Information") || block("E-Signature")?.closest(sectionSelector);
    if (!scope) return;
    const radios = [...scope.querySelectorAll('input[type=radio][id*="ORA_DISABILITY_STATUS"]')].filter(fieldShown);
    if (!radios.length && !block("Disability Information")) return;
    const suffix = ["ORA_PER_YES_US", "ORA_PER_NO_US", "ORA_PER_NO_ANSWER_US"][oracleDisclosureOptions.disability.indexOf(value)];
    const radio = unique(radios.filter(input => {
      const labels = [...input.labels || []].map(label => normalize(label.innerText));
      labels.push(normalize(input.getAttribute("aria-label")));
      const known = labels.filter(text => oracleDisclosureOptions.disability.some(item => normalize(item) === text));
      return known.length ? known.every(text => text === normalize(value)) : input.id.endsWith("-" + suffix);
    }));
    if (!oracleDisclosureOptions.disability.includes(value) || !radio || radio.disabled)
      throw new Error("Check the disability question. The saved option is unavailable.");
    if (radios.some(item => item !== radio && item.checked))
      throw new Error("The existing disability answer differs from your settings. Review it in Oracle.");
    if (!radio.checked) click(run, [...radio.labels || []].find(visible) || radio);
    if (!await until(run, () => radio.isConnected && radio.checked, 1800))
      throw new Error("Oracle did not confirm the disability choice.");
  }

  async function setEarliestDate(run) {
    const fields = findAll(document, '.apply-flow-block--extra-information input[name="earliestAvailableDate"]');
    if (!fields.length) return "";
    const start = oracleEarliestDate();
    const values = {
      year: String(start.getFullYear()),
      month: start.toLocaleDateString("en-US", { month: "long" }),
      day: String(start.getDate()),
    };
    const selections = Object.entries(values).map(([part, value]) => {
      const field = unique(fields.filter((item) => item.id.startsWith(part + "-earliestAvailableDate-")));
      if (!field) throw new Error("Review Earliest Available Date. Oracle’s " + part + " picker could not be found.");
      return { field, value, part };
    });
    for (const { field, value, part } of selections) {
      await chooseOption(run, field, "Earliest Available Date " + part, value);
    }
    if (selections.some(({ field, value }) => !field.isConnected || normalize(field.value) !== normalize(value))) {
      throw new Error("Review Earliest Available Date. Oracle changed part of the date during selection.");
    }
    return start.toLocaleDateString("en-US", { dateStyle: "long" });
  }

  function submitButton() {
    const nav = unique(findAll(document, navigation));
    return nav ? namedButton(nav, "Submit", "button.apply-flow-pagination__submit-button") : null;
  }

  const modalSelector = 'dialog[open], [role="dialog"], [role="alertdialog"], [aria-modal="true"]';

  function accuracyButton(dialogs) {
    const dialog = unique(dialogs);
    const message = normalize(dialog?.innerText);
    const title = dialog && findAll(dialog, 'h1,h2,h3,[role=heading],#ce-guidance-title')
      .some(el => normalize(el.innerText) === "before submitting");
    const ok = dialog && namedButton(dialog, "OK");
    if (!title || !message.includes("ensure your resume and job application contain accurate and identical information") ||
        !message.includes("you will not be able to edit after submission") ||
        dialog.querySelector("input,select,textarea") || !available(ok)) return null;
    return ok;

  }

  // A user may finish a paused application manually. Acknowledge only the matching notice.
  document.addEventListener("focusin", async event => {
    const field = event.target;
    const job = oracleJob(location.href);
    if (activeRun || !event.isTrusted || !job?.applying || sectionNumber() !== 3 ||
        !field.matches("input") || !field.closest(signatureSelector) ||
        ![...field.labels || []].some(label => normalize(label.innerText).replace(/\s*\*$/, "") === "full name")) return;
    const { settings } = await chrome.storage.local.get("settings");
    if (!settings?.autoMode || !settings.autoSubmit) return;
    const deadline = Date.now() + 1800;
    while (Date.now() < deadline && !activeRun && oracleJob(location.href)?.id === job.id &&
           /\/apply\/section\/3\/?$/.test(location.pathname)) {
      const open = findAll(document, modalSelector);
      if (open.length) {
        accuracyButton(open)?.click();
        return;
      }
      await new Promise(resolve => setTimeout(resolve, 100));
    }
  }, true);

  async function focusSignature(run, field) {
    checkJob(run);
    if (!findAll(document, modalSelector).length) {
      field.focus();
      if (!findAll(document, modalSelector).length) click(run, field);
    }
    // Allow for the focus event to render the notice asynchronously.
    const dialogs = await until(run, () => {
      const open = findAll(document, modalSelector);
      return open.length && open;
    }, 950);
    if (!dialogs) return;
    const ok = accuracyButton(dialogs);
    if (!ok) {
      throw new Error("Review the open Oracle dialog before signing. No application was submitted.");
    }
    click(run, ok);
    if (!await until(run, () => !findAll(document, modalSelector).length, 3000))
      throw new Error("Review the Before submitting notice in Oracle.");
  }

  async function signAndSubmit(run, signature, section, fullName) {
    if (!fullName) throw new Error("Save your full name in Applicant settings to sign and submit in Auto mode.");
    const { field } = labelledControl(signature, "Full Name");
    const inReview = () => /\/apply\/section\/3\/?$/.test(location.pathname) && sectionNumber() === 3 && visible(section);
    if (!(field instanceof HTMLInputElement) || field.type !== "text" || field.readOnly || !available(field) ||
        !inReview() || !submitButton()) {
      throw new Error("Oracle’s signature or Submit control is unavailable. Review section 3.");
    }
    if (field.value.trim() && normalize(field.value) !== normalize(fullName)) {
      throw new Error("The signature on Oracle differs from your saved full name. Review it before submitting.");
    }

    const attempt = await chrome.runtime.sendMessage({ command: "reserve-submit", runId: run.runId, fullName });
    checkJob(run);
    if (attempt?.status === "already-attempted") {
      throw new Error("The helper already attempted to finish this requisition in this Chrome session. Check Oracle for confirmation.");
    }
    if (attempt?.status !== "reserved") {
      throw new Error(attempt?.reason ?? "Chrome could not authorize Auto Submit. Review section 3.");
    }
    if (!inReview() || !available(field) || missingFields(section, true).length ||
        (field.value.trim() && normalize(field.value) !== normalize(fullName))) {
      throw new Error("The Oracle form changed. Review section 3 before submitting.");
    }

    showStatus("Signing with your saved full name and checking Oracle’s Submit button.", run);
    if (field.value !== fullName) {
      await focusSignature(run, field);
      checkJob(run);
      if (!inReview() || !available(field) || !signature.contains(field) || missingFields(section, true).length ||
          (field.value.trim() && normalize(field.value) !== normalize(fullName)))
        throw new Error("Oracle changed the form. Review it before signing.");
      setInputValue(field, fullName);
      field.blur();
    }
    const readyToSubmit = () => {
      const button = submitButton();
      return !findAll(document, modalSelector).length && inReview() && available(field) && field.value === fullName &&
        !missingFields(section).length && !findAll(section, loadingSelector).length && available(button) && button;
    };
    const submit = await until(run, readyToSubmit, wait.fields);
    if (!submit || readyToSubmit() !== submit) {
      throw new Error("Oracle did not enable Submit after the signature. Review the application on Oracle.");
    }
    click(run, submit);
    showStatus("Submit clicked. Check Oracle for the application confirmation.");
  }

  async function review(run, settings) {
    const signature = block("E-Signature");
    const section = signature?.closest(sectionSelector);
    if (!section) throw new Error("Oracle’s E-Signature block could not be recognized.");
    const diversity = block("Diversity Information");
    const veteran = block("Veteran Information - United States");
    const choices = [];
    if (settings.ethnicity === "yes" || settings.ethnicity === "no") {
      choices.push(() => setCheckbox(run, diversity, "I am Hispanic or Latino.", settings.ethnicity === "yes"));
    }
    if (settings.useRaces && settings.races?.length) {
      choices.push(() => {
        for (const choice of oracleRaceChoices) {
          setCheckbox(run, diversity, choice, settings.races.includes(choice));
        }
      });
    }
    if (settings.gender) choices.push(() => retainGender(run, settings.gender));
    if (settings.veteran) {
      choices.push(() => chooseOption(run, labelledControl(veteran, "Veteran Status").field, "Veteran Status", settings.veteran));
    }
    if (settings.disability) choices.push(() => setDisability(run, settings.disability));

    const errors = [];
    let date = "";
    try {
      date = await setEarliestDate(run);
    } catch (error) {
      checkJob(run);
      errors.push(error.message);
    }
    // Only the question block uses learned answers. Existing settings own disclosures and signatures.
    // An already open tab can still have the previous Auto mode registration.
    const learning = globalThis.answerLearning;
    const questions = learning && globalThis.oracleQuestionBlock?.();
    if (questions && section.contains(questions) && globalThis.applicationFields) {
      await learning.ready;
      const filler = globalThis.applicationFields.create({}, "oracle");
      const done = await until(run, () => {
        if (!visible(questions)) return true;
        filler.fill(questions, "application questions", false);
        return !filler.menu && !filler.pending;
      }, wait.fields);
      if (!done || filler.unmatched) errors.push("Check the learned dropdown choices before submitting.");
    }
    const preparationErrors = errors.length;
    if (choices.length) showStatus("Applying your saved voluntary choices.", run);
    for (const applyChoice of choices) {
      checkJob(run);
      try {
        await applyChoice();
      } catch (error) {
        checkJob(run);
        errors.push(error.message);
      }
    }

    if (settings.gender && !errors.length) {
      const field = labelledControl(block("Diversity Information"), "Gender").field;
      if (!confirmedPicker(field)) await retainGender(run, settings.gender);
    }
    const expand = namedButton(signature, "Show More");
    if (available(expand)) click(run, expand);
    // Allow disclosure validation to settle after Oracle closes the last menu.
    let missing = [];
    const settled = await until(run, () => {
      missing = missingFields(section, true);
      return !missing.length && !findAll(section, loadingSelector).length;
    }, 1700);
    if (!settled && !missing.length) errors.push("Oracle is still loading section 3. Review it before signing.");
    if (run.startedBeforeReview && settings.autoMode && settings.autoSubmit && !missing.length && !errors.length) {
      await signAndSubmit(run, signature, section, (settings.fullName ?? "").trim());
      return;
    }
    const directReview = settings.autoMode && settings.autoSubmit && !run.startedBeforeReview;
    const genderMissing = missing.some(name => normalize(name) === "gender");
    if (genderMissing && !settings.gender) {
      errors.push("No Gender choice is saved. Choose it in Oracle or save your preference in Applicant settings.");
    }
    if (genderMissing) block("Diversity Information")?.querySelector('input[id*="GENDER" i]')?.scrollIntoView({ block: "center" });
    const outcome = !choices.length ? "Save voluntary choices in Applicant settings to fill them automatically." :
      genderMissing || errors.length > preparationErrors ? "Some saved choices need review." : "Saved voluntary choices applied.";
    const instruction = missing.length ? "Complete the fields below before signing." :
      directReview ? "Opened directly on section 3. Automatic signing only runs after starting before review." :
      "Review the application, then sign and submit in Oracle.";
    const dateStatus = date ? " Earliest available date set to " + date + "." : "";
    showStatus(outcome + dateStatus + " " + instruction, null, {
      details: [...missing, ...errors],
      options: genderMissing || !choices.length || errors.length > preparationErrors,
    });
  }

  chrome.runtime.onMessage.addListener((message, sender, respond) => {
    if (sender.id !== chrome.runtime.id || message.command !== "prepare") return;
    if (activeRun || lastRunId === message.runId) {
      respond({ started: false });
      return;
    }
    const run = {
      origin: message.origin, jobId: message.jobId, runId: message.runId,
      startedBeforeReview: message.startedBeforeReview, codeRequested: message.codeRequested,
      controller: new AbortController(),
    };
    activeRun = run;
    lastRunId = run.runId;
    respond({ started: true });
    Promise.resolve().then(() => checkJob(run)).then(() => prepare(run, message.settings ?? {}))
      .catch((error) => showStatus(error.message))
      .finally(() => {
        activeRun = null;
        chrome.runtime.sendMessage({ command: "finished", runId: run.runId }).catch(() => {});
      });
  });
})();

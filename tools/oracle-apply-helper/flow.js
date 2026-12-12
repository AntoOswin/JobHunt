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

  function showStatus(message, run = null) {
    if (!notice?.host.isConnected) {
      const host = document.createElement("div");
      host.id = "oracle-apply-helper-notice";
      const shadow = host.attachShadow({ mode: "open" });
      shadow.innerHTML = '<style>:host{all:initial;position:fixed;top:12px;right:12px;z-index:2147483647;pointer-events:none;width:min(350px,calc(100vw - 24px));font:14px/1.4 system-ui,sans-serif;color:#182530}.box{background:#fff;border:1px solid #8798a6;border-radius:8px;padding:11px;box-shadow:0 3px 12px #17252d30}strong{display:block;margin-bottom:4px}p{margin:0 0 8px}button{font:inherit;cursor:pointer;pointer-events:auto}</style><div class="box"><strong>Oracle Apply Helper</strong><p role="status"></p><button type="button"></button></div>';
      notice = { host, text: shadow.querySelector("p"), button: shadow.querySelector("button") };
      document.body.append(host);
    }
    notice.text.textContent = message;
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
      const control = label.control || group?.querySelector(fieldSelector);
      if (control) fields.add(control);
      else missing.push(label.textContent.replace(/\s*\*\s*$/, "").trim() || "required field");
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
        filled = Boolean(field.value?.trim()) && !field.validity?.typeMismatch;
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
      if (missing.length) throw new Error("Review these fields on section " + step + ": " + missing.join(", ") + ".");
      throw new Error(expectedSectionSeen ? "Section " + step + " is still loading or Next is unavailable." : pendingMessage);
    }
    click(run, next);
    const changed = await until(run, () => sectionNumber() === step + 1, wait.page);
    if (!changed) {
      const section = getSection();
      const problems = section ? missingFields(section) : [];
      throw new Error(problems.length ? "Review these fields on section " + step + ": " + problems.join(", ") + "." :
        "Oracle stayed on section " + step + ". Review any message on the page and continue from there.");
    }
  }

  async function beginApplication(run) {
    const startingJob = checkJob(run);
    if (startingJob.applying || sectionNumber()) return;
    showStatus("Looking for Apply Now on requisition " + run.jobId + ".", run);
    const apply = await until(run, () => {
      const button = namedButton(document, "Apply Now", "button.apply-now-button--apply-now");
      return available(button) && button;
    }, wait.page);
    if (!apply) throw new Error("Apply Now is unavailable for this requisition.");
    click(run, apply);
    if (!await until(run, () => oracleJob(location.href)?.applying || sectionNumber(), wait.page)) {
      throw new Error("Oracle did not open the application. Check the page and start again.");
    }
  }

  function emailField() {
    const job = oracleJob(location.href);
    if (!job?.applying || !/\/apply\/email\/?$/.test(location.pathname)) return null;
    return unique(findAll(document, 'input[type="email"][name="primary-email"], input[type="email"][autocomplete="email"]')
      .filter((field) => [...field.labels ?? []].some((label) => normalize(label.textContent) === "email address")));
  }

  function fillEmail(run, field, email) {
    checkJob(run);
    if (field.value && normalize(field.value) !== normalize(email)) {
      throw new Error("Oracle shows a different email from this Chrome profile’s helper settings. Review the email on the page.");
    }
    if (field.value || !email || !available(field)) return;
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(field, email);
    field.dispatchEvent(new Event("input", { bubbles: true }));
    field.dispatchEvent(new Event("change", { bubbles: true }));
  }

  async function prepare(run, settings) {
    await beginApplication(run);
    if (!sectionNumber()) {
      const ready = await until(run, () => sectionNumber() || emailField(), wait.page);
      if (ready instanceof HTMLInputElement) {
        const email = (settings.email ?? "").trim();
        if (email) fillEmail(run, ready, email);
      }
      if (!sectionNumber()) {
        showStatus("Complete Oracle’s email, terms and verification steps. Click Verify to continue.", run);
        if (!await until(run, sectionNumber, wait.verification)) {
          throw new Error("After you verify your email, open the toolbar and select Prepare application again.");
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
    showStatus("Section 3 is ready. Use Fill saved choices in the toolbar, then review the application.");
  }

  function labelledControl(scope, name) {
    const label = unique(findAll(scope, "label")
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

  async function chooseOption(run, scope, name, value) {
    const { field } = labelledControl(scope, name);
    if (normalize(field.value) === normalize(value)) return;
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
    if (!await until(run, () => normalize(field.value) === normalize(value), wait.options)) {
      throw new Error("Oracle did not confirm the selected " + name + " option. Verify the field before continuing.");
    }
  }

  async function review(run, settings) {
    if (sectionNumber() !== 3) throw new Error("Fill saved choices is available on section 3.");
    const signature = block("E-Signature");
    const section = signature?.closest(sectionSelector);
    if (!section) throw new Error("Oracle’s E-Signature block could not be recognized.");
    showStatus("Applying the saved voluntary choices. Review them on the page.", run);
    const diversity = block("Diversity Information");
    if ((settings.ethnicity || settings.useRaces || settings.gender) && !diversity) {
      throw new Error("Oracle’s Diversity Information block could not be recognized.");
    }
    if (settings.ethnicity === "yes" || settings.ethnicity === "no") {
      setCheckbox(run, diversity, "I am Hispanic or Latino.", settings.ethnicity === "yes");
    }
    if (settings.useRaces) {
      for (const choice of oracleRaceChoices) {
        setCheckbox(run, diversity, choice, (settings.races ?? []).includes(choice));
      }
    }
    if (settings.gender) await chooseOption(run, diversity, "Gender", settings.gender);
    if (settings.veteran) {
      const veteran = block("Veteran Information - United States");
      if (!veteran) throw new Error("Oracle’s U.S. Veteran Information block could not be recognized.");
      await chooseOption(run, veteran, "Veteran Status", settings.veteran);
    }

    const expand = namedButton(signature, "Show More");
    if (available(expand)) click(run, expand);
    const missing = missingFields(section, true);
    showStatus(missing.length ? "Review the saved choices and answer these fields before signing: " + missing.join(", ") + "." :
      "Review the application and the e-signature statement. Sign and submit in Oracle when ready.");
  }

  chrome.runtime.onMessage.addListener((message, sender, respond) => {
    if (sender.id !== chrome.runtime.id || !["prepare", "review"].includes(message.command)) return;
    if (activeRun) {
      respond({ message: "A helper action is already running. See the status on the Oracle page." });
      return;
    }
    const run = { origin: message.origin, jobId: message.jobId, controller: new AbortController() };
    activeRun = run;
    const operation = message.command === "prepare" ? prepare : review;
    respond({ message: "Started. Follow the status on the Oracle page." });
    Promise.resolve().then(() => checkJob(run)).then(() => operation(run, message.settings ?? {}))
      .catch((error) => showStatus(error.message))
      .finally(() => { activeRun = null; });
  });
})();

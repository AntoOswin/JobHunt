(() => {
  const normalize = value => (value || "").replace(/\s+/g, " ").trim().replace(/\s*\*$/, "").toLowerCase();
  const visible = element => element?.isConnected && element.getClientRects().length > 0 &&
    !element.closest('[hidden], [inert], [aria-hidden=true]') && getComputedStyle(element).visibility === "visible";
  const available = element => visible(element) && !element.matches(":disabled, [aria-disabled=true], [readonly]");
  const shown = (selector, root = document) => [...root.querySelectorAll(selector)].filter(visible);
  const unique = items => items.length === 1 ? items[0] : null;
  const byId = id => unique(shown('[data-automation-id="' + id + '"]'));
  const methods = ["useMyLastApplication", "autofillWithResume", "applyManually"];
  const fieldNames = {
    firstName: ["First Name", "Given Name", "Given Name(s)", "legalNameSection_firstName"],
    lastName: ["Last Name", "Family Name", "Family Name(s)", "Surname", "legalNameSection_lastName"],
    email: ["Email", "Email Address", "emailAddress"],
    phone: ["Phone Number", "phone-number", "phoneNumber", "phone-number-input"],
    phoneType: ["Phone Device Type", "phoneType", "phone-device-type"],
    country: ["Country", "Country/Region", "countryDropdown"],
    address1: ["Address Line 1", "addressLine1", "addressSection_addressLine1"],
    address2: ["Address Line 2", "addressLine2", "addressSection_addressLine2"],
    city: ["City", "Town/City", "addressSection_city"],
    state: ["State", "Province", "State/Province", "countryRegion", "addressSection_countryRegion"],
    postal: ["Postal Code", "ZIP Code", "postalCode", "addressSection_postalCode"],
    linkedin: ["LinkedIn", "LinkedIn URL", "LinkedIn Profile", "LinkedIn Profile URL", "linkedInAccount"],
    website: ["Website", "Website URL", "Personal Website", "websiteUrl"],
  };
  const aliases = new Map();
  for (const [key, names] of Object.entries(fieldNames)) {
    for (const name of names) aliases.set(normalize(name), key);
  }

  let settings;
  let run;
  let notice;
  let stoppedJob;

  function status(message) {
    if (!notice?.isConnected) {
      notice = document.createElement("div");
      notice.id = "workday-apply-helper";
      const shadow = notice.attachShadow({ mode: "open" });
      shadow.innerHTML = '<style>:host{all:initial;position:fixed;right:14px;bottom:74px;max-width:min(310px,85vw);z-index:2147483647;font:14px/1.45 system-ui;color:#172e46;background:white;border:1px solid #a8bdd4;border-radius:10px;box-shadow:0 6px 22px #102e4626;padding:15px}p{margin:6px 0 12px}button{font:inherit;cursor:pointer;border:1px solid #becfe0;background:#f6f9fc;color:#16477d;padding:4px 10px;border-radius:5px}</style><strong>Workday Apply Helper</strong><p role="status"></p><button>Stop</button> <button>Settings</button>';
      shadow.querySelector("button").onclick = stop;
      shadow.querySelector("button:last-child").onclick = () => chrome.runtime.sendMessage({ command: "settings" });
      document.body.append(notice);
    }
    const text = notice.shadowRoot.querySelector("p");
    if (text.textContent !== message) text.textContent = message;
  }

  function stop() {
    stoppedJob = run?.key;
    run = null;
    notice?.remove();
  }

  function start(job, fromToolbar) {
    stoppedJob = null;
    run = {
      key: job.key, fromToolbar, opened: false, chose: false, touched: new WeakSet(),
      advanced: new Set(), page: "", changed: Date.now(), count: 0, dropdown: null,
    };
  }

  function matchesJob(link, job) {
    if (!available(link)) return false;
    if (!link.href) return link.tagName === "BUTTON";
    const target = workdayJob(link.href);
    return target?.applying && target.key === job.key && link.target !== "_blank";
  }

  function labelOf(field) {
    const labelled = (field.getAttribute("aria-labelledby") || "").split(/\s+/)
      .map(id => document.getElementById(id)?.textContent).filter(Boolean).join(" ");
    return normalize(field.labels?.[0]?.textContent || field.getAttribute("aria-label") || labelled ||
      field.closest('[data-automation-id^="formField-"]')?.querySelector("label,legend")?.textContent);
  }

  function profileKey(field) {
    if (field.closest('[data-automation-id*="preferredName" i], [id*="preferredName" i]')) return;
    const values = [field.dataset.automationId, field.id, labelOf(field)];
    const keys = new Set(values.map(name => aliases.get(normalize(name))).filter(Boolean));
    return unique([...keys]);
  }

  function setText(field, value) {
    const prototype = field instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(prototype, "value").set.call(field, value);
    field.dispatchEvent(new Event("input", { bubbles: true }));
    field.dispatchEvent(new Event("change", { bubbles: true }));
    field.blur();
  }

  function choose(field, value) {
    if (field.tagName === "SELECT") {
      const option = unique([...field.options].filter(item => !item.disabled && normalize(item.text) === normalize(value)));
      if (field.value || !option) return false;
      field.value = option.value;
      field.dispatchEvent(new Event("change", { bubbles: true }));
    } else if (field.tagName === "BUTTON") {
      if (!/^(select one|select|choose one|please select|select an option|)$/.test(normalize(field.innerText))) return false;
      if (shown('[role=listbox]').length) return false;
      run.dropdown = { field, value, openedAt: Date.now() };
      field.click();
    } else {
      if (field.value || field.matches('[role=combobox], [autocomplete=one-time-code]')) return false;
      if (field.maxLength >= 0 && field.maxLength < value.length) return false;
      setText(field, value);
    }
    return true;
  }

  function finishDropdown() {
    const { field, value, openedAt } = run.dropdown;
    const listId = field.getAttribute("aria-controls") || field.getAttribute("aria-owns");
    const list = listId ? document.getElementById(listId) : unique(shown('[role=listbox]'));
    const option = visible(list) && unique(shown('[role=option]', list)
      .filter(item => available(item) && normalize(item.innerText) === normalize(value)));
    if (available(field) && option && field.getAttribute("aria-expanded") !== "false") {
      run.dropdown = null;
      option.click();
      run.count++;
      run.changed = Date.now();
    } else if (Date.now() - openedAt > 3000) {
      run.dropdown = null;
      run.needsReview = true;
      status("Choose the dropdown value manually and review this page.");
    }
  }

  function savedAnswer(question) {
    const matches = (settings.answers || []).filter(pair => normalize(pair.question) === question);
    return unique(matches)?.answer;
  }

  function fillRadioGroups() {
    for (const group of shown('[role=radiogroup], fieldset')) {
      if (run.touched.has(group) || group.closest('[role=dialog]') ||
          group.querySelector('input:checked, [aria-checked=true]')) continue;
      const question = labelOf(group) || normalize(group.querySelector("legend")?.textContent);
      const answer = question && savedAnswer(question);
      if (!answer) continue;
      const choices = shown('input[type=radio], [role=radio]', group);
      const choice = unique(choices.filter(item => available(item) &&
        (labelOf(item) || normalize(item.innerText)) === normalize(answer)));
      if (!choice) continue;
      run.touched.add(group);
      choice.click();
      run.count++;
    }
  }

  function fill(step) {
    const questions = step.startsWith("application questions");
    if (questions) fillRadioGroups();
    const fields = shown('input:is([type=text],[type=tel],[type=email],[type=url],:not([type])), textarea, select, button[aria-haspopup=listbox], button[role=combobox]')
      .filter(field => available(field) && !field.closest('header,nav,footer,[role=dialog]'));
    const groups = new Map();
    for (const field of fields) {
      const key = questions ? labelOf(field) : profileKey(field);
      if (!key || (step === "my experience" && !["website", "linkedin"].includes(key))) continue;
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(field);
    }
    for (const [key, controls] of groups) {
      const field = unique(controls);
      if (!field || run.touched.has(field)) continue;
      const value = questions ? savedAnswer(key) : settings[key];
      if (!value) continue;
      run.touched.add(field);
      if (choose(field, value)) {
        run.changed = Date.now();
        if (run.dropdown) return;
        run.count++;
      }
    }
  }

  function missingRequired() {
    const missing = [];
    for (const field of shown('[required], [aria-required=true], [aria-invalid=true]')) {
      if (field.matches(":disabled")) continue;
      let empty = false;
      if (field.type === "radio") {
        empty = ![...document.getElementsByName(field.name)].some(item => item.checked);
      } else if (field.type === "checkbox") empty = !field.checked;
      else if ("value" in field && field.tagName !== "BUTTON") empty = !field.value.trim();
      else empty = !field.querySelector('[aria-checked=true], :checked') &&
        /^(select one|select|choose one|please select|select an option|)$/.test(normalize(field.innerText));
      if (empty || field.matches(':invalid, [aria-invalid=true]')) missing.push(labelOf(field) || "required field");
    }
    return [...new Set(missing)];
  }

  function processStep(step) {
    if (step !== run.page) {
      run.page = step;
      run.changed = Date.now();
      run.count = 0;
      run.dropdown = null;
      run.needsReview = false;
    }
    if (run.dropdown) return finishDropdown();
    if (shown('[aria-busy=true],[role=progressbar]').length) {
      run.changed = Date.now();
      return status("Waiting for Workday to finish loading.");
    }
    if (shown('[role=dialog],[role=listbox]').length) return status("Finish the open selection or dialog in Workday.");
    if (step === "review" || step === "review and submit") return status("Review your application and submit it in Workday.");
    if (!["my information", "my experience"].includes(step) && !step.startsWith("application questions")) {
      return status("Complete this step yourself. The helper will check the next page.");
    }
    fill(step);
    if (run.dropdown) return;
    const missing = missingRequired();
    if (missing.length) return status("Complete these fields in Workday — " + missing.slice(0, 4).join(", ") + ".");
    const next = byId("bottom-navigation-next-button");
    const ready = settings.advance && !run.needsReview && !run.advanced.has(step) &&
      ["my information", "my experience"].includes(step) && available(next) &&
      normalize(next.innerText) === "save and continue" && !shown('[role=alert]').some(el => el.innerText.trim()) &&
      !shown('input[type=checkbox]:not(:checked), input:invalid, textarea:invalid, select:invalid').length;
    if (!ready) return status("Filled " + run.count + " fields. Review this step and continue in Workday.");
    if (Date.now() - run.changed < 1800) return status("Checking this step before Save and Continue.");
    run.advanced.add(step);
    next.click();
  }

  function tick() {
    const job = workdayJob(location.href);
    if (run && run.key !== job?.key) stop();
    if (!job || !settings) return;
    const choices = methods.map(byId).filter(Boolean);
    if (!run && settings.automatic && job.key !== stoppedJob && (job.applying || choices.length)) start(job, false);
    if (!run) return;
    if (shown('input[type=password], input[autocomplete=one-time-code], [data-automation-id=signInSubmitButton]').length) {
      return status("Sign in or create your employer account in Workday. The helper waits here.");
    }
    if (choices.length) {
      const choice = methods.includes(settings.method) && byId(settings.method);
      if (!run.chose && matchesJob(choice, job)) {
        run.chose = true;
        choice.click();
      } else status("Choose how to apply in Workday.");
      return;
    }
    if (!job.applying) {
      const apply = byId("adventureButton");
      if (run.fromToolbar && !run.opened && matchesJob(apply, job) && normalize(apply.innerText) === "apply") {
        run.opened = true;
        apply.click();
      }
      return status("Open Apply or choose a starting method in Workday.");
    }
    const headings = shown('h1,h2,[role=heading],[data-automation-id=pageHeaderTitle],[aria-current=step]');
    const step = unique([...new Set(headings.map(item => normalize(item.innerText))
      .filter(text => /^(my information|my experience|application questions(?: \d+(?: of \d+)?)?|review|review and submit)$/.test(text)))]) || "";
    if (!step) return status("Complete this step in Workday. The helper waits for a recognized application page.");
    processStep(step);
  }

  function update() {
    try {
      tick();
    } catch {
      if (run) {
        stop();
        status("The form changed. Check the page and click the toolbar icon to try again.");
      }
    }
  }

  chrome.runtime.onMessage.addListener((message, sender) => {
    if (sender.id !== chrome.runtime.id || message.command !== "start") return;
    const job = workdayJob(location.href);
    if (!job) return;
    start(job, true);
    update();
  });
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area !== "local" || !changes.settings) return;
    settings = changes.settings.newValue || {};
    if (run && !run.fromToolbar && !settings.automatic) stop();
  });
  chrome.storage.local.get("settings").then(result => {
    settings = result.settings || {};
    update();
  });
  window.setInterval(update, 600);
})();

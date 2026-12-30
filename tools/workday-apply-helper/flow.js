(() => {
  const { shown, available, normalize, unique, labelOf } = applicationFields;
  const byId = id => unique(shown('[data-automation-id="' + id + '"]'));
  const methods = ["useMyLastApplication", "autofillWithResume", "applyManually"];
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
      const fillButton = document.createElement("button");
      fillButton.textContent = "Fill now";
      fillButton.className = "fill";
      fillButton.hidden = true;
      fillButton.onclick = event => {
        const job = workdayJob(location.href);
        if (!event.isTrusted || !job?.applying || !currentStep()) return;
        start(job, true);
        run.fillOnly = true;
        update();
      };
      shadow.append(fillButton);
      document.body.append(notice);
    }
    if (run?.page) message = workdayEmployer() + " / " + run.page + " — " + message;
    if (run?.page && !run.page.startsWith("review") && run.page !== "my experience") {
      if (answerLearning.enabled) {
        const { approved, pending } = answerLearning.counts(workdayEmployer(), run.page);
        message += " Learning on. " + approved + " approved here, " + pending + " awaiting review.";
        if (pending) message += " Open Learning to approve.";
        else if (!approved && !run.filler?.count) message += " Add rules or approve answers for this employer.";
      } else message += " Learning off. Enable Learning Mode in Settings to record edits.";
    }
    const text = notice.shadowRoot.querySelector("p");
    if (text.textContent !== message) text.textContent = message;
  }

  function stop() {
    stoppedJob = run?.key || workdayJob(location.href)?.key;
    run = null;
    notice?.remove();
  }

  function start(job, fromToolbar) {
    stoppedJob = null;
    run = {
      key: job.key, fromToolbar, opened: false, chose: false, gates: new WeakSet(),
      advanced: new Set(), page: "", changed: Date.now(),
    };
    const current = run;
    run.signIn = workdaySignIn(current, () => run === current && settings.method === "useMyLastApplication", status);
  }

  function matchesJob(link, job) {
    if (!available(link)) return false;
    if (!link.href) return link.tagName === "BUTTON";
    const target = workdayJob(link.href);
    return target?.applying && target.key === job.key && link.target !== "_blank";
  }

  function missingRequired() {
    const root = applicationRoot();
    const missing = new Set();
    const fields = new Set(shown('[required], [aria-required=true], [aria-invalid=true], input:invalid, select:invalid, textarea:invalid', root));
    // Some employers render a required star without marking the input itself.
    for (const wrapper of shown('[data-automation-id^="formField-"]', root)) {
      const label = wrapper.querySelector("legend, label");
      if (!label?.textContent.trim().endsWith("*")) continue;
      const group = shown('input[type=radio], [role=radio], input[type=checkbox], [role=checkbox]', wrapper);
      if (group.length) {
        if (!group.some(selected)) missing.add(normalize(label.textContent));
        continue;
      }
      const field = unique(shown('input, select, textarea, button[aria-haspopup=listbox]', wrapper));
      if (field) fields.add(field);
    }
    for (const field of fields) {
      if (field.matches(":disabled")) continue;
      let empty = false;
      if (field.matches('[role=radiogroup],fieldset')) empty = !field.querySelector('[aria-checked=true], :checked');
      else if (field.matches('[role=checkbox],input[type=checkbox]')) empty = !selected(field);
      else if (field.type === "radio") {
        empty = ![...document.getElementsByName(field.name)].some(item => item.checked);
      } else if (field.matches("select") || applicationFields.isMenu(field)) {
        empty = !applicationFields.selected(field);
      } else if ("value" in field) empty = !field.value.trim();
      else empty = !field.querySelector('[aria-checked=true], :checked') &&
        /^(select one|select|choose one|please select|select an option|)$/.test(normalize(field.innerText));
      if (empty || field.matches(':invalid, [aria-invalid=true]')) missing.add(labelOf(field) || "required field");
    }
    return [...missing];
  }

  const footer = '[data-automation-id=pageFooterNextButton],[data-automation-id=bottom-navigation-next-button],' +
    '[data-automation-id=pageFooterSubmitButton],[data-automation-id=bottom-navigation-submit-button]';
  const submitText = /^(submit|submit application)$/;
  const selected = el => el.checked || el.getAttribute("aria-checked") === "true";

  function terms(root) {
    return shown('input[type=checkbox],[role=checkbox]:not(input)', root).filter(field => {
      if (field.closest('header,footer,nav,[role=dialog]') || field.querySelector("input")) return false;
      const label = labelOf(field) || normalize(field.innerText);
      const text = label.replace(/[.*\s]+$/, "");
      if (answerLearning.blocked(label) || /\b(not|decline|receive|contact me|marketing|newsletter|job alerts?|promotions?|talent community|sms)\b/.test(text)) return false;
      const termsField = field.closest('[data-automation-id*="termsAndConditions" i],[data-automation-id*="termsAndAgreement" i]');
      const section = field.closest('section,fieldset,[role=group]');
      const heading = section?.querySelector('legend,h2,h3,h4,[role=heading]');
      if (termsField || /^terms (and|&) conditions$/.test(normalize(heading?.innerText))) {
        if (/^(i )?(accept|agree|acknowledge)$/.test(text) || (termsField && !text)) return true;
      }
      return /\bterms\s*(?:and|&)\s*conditions\b/.test(text) &&
        /^(?:yes,?\s+)?(?:i\s+)?(?:have read|understand|agree|accept|acknowledge|consent)\b/.test(text);
    });
  }

  function blocked(root) {
    return root.matches('[aria-busy=true]') ||
      shown('[aria-busy=true],[role=progressbar]:not([aria-valuenow])', root).length ||
      shown('[role=dialog],[role=alertdialog]').some(dialog => !dialog.contains(root));
  }

  function hasErrors() {
    return shown('[role=alert],[data-automation-id=errorMessage],[data-automation-id=errorSummary]').some(el => el.innerText.trim());
  }

  function actionFor(step, root) {
    const review = step.startsWith("review");
    const buttons = shown("button").filter(el => !el.closest('[role=dialog], [role=alertdialog], nav, header') &&
      (el.matches(footer) || root.contains(el) || el.closest('footer')) &&
      (normalize(el.innerText) === "save and continue" ||
        ((review || el.matches(footer) || el.closest('footer')) && submitText.test(normalize(el.innerText)))));
    const button = unique(buttons);
    if (!available(button)) return;
    const submit = submitText.test(normalize(button.innerText));
    const toolbarAdvance = settings.advance && !submit && ["my information", "my experience"].includes(step);
    if (!run.fillOnly && (settings.automatic || toolbarAdvance)) return { button, submit };
  }

  async function submitOnce(current, step, button) {
    const result = await chrome.runtime.sendMessage({ command: "reserve-submit", job: current.key });
    if (run !== current || currentStep() !== step || !settings.automatic) return;
    if (result !== "reserved") {
      current.finalStatus = result === "duplicate" ? "Submit already attempted for this job. Check Workday for confirmation." :
        "Automatic submission paused. Review this job in Workday.";
      return status(current.finalStatus);
    }
    const root = applicationRoot();
    const job = workdayJob(location.href);
    const action = actionFor(step, root);
    if (!job?.applying || job.key !== current.key || !action?.submit || action.button !== button ||
        blocked(root) || hasErrors() || applicationFields.openMenus().length || missingRequired().length ||
        terms(root).some(el => !selected(el)) || current.changed !== current.submitStarted) {
      current.finalStatus = "The form changed. Review it before submitting manually.";
    } else {
      current.finalStatus = "Submit clicked. Check Workday for confirmation.";
      button.click();
    }
    status(current.finalStatus);
  }

  function processStep(step) {
    if (run.finalStatus) return status(run.finalStatus);
    const root = applicationRoot();
    const stage = step + "|" + (unique(shown('[aria-current=step]'))?.innerText || "");
    if (stage !== run.stage || !run.page || run.root !== root) {
      run.stage = stage;
      run.root = root;
      run.page = step;
      run.filler = applicationFields.create(settings, workdayEmployer());
      run.referral = workdayReferral(settings, workdayEmployer(), step);
      run.changed = Date.now();
      run.lastAction = null;
    }
    const filler = run.filler;
    if (filler.menu) return filler.fill(root, step);
    if (blocked(root)) {
      run.changed = Date.now();
      return status("Waiting for Workday to finish loading or an open dialog to close.");
    }
    const review = step.startsWith("review");
    const experience = step === "my experience";
    if (!review && !experience) {
      const message = run.referral(root, filler);
      if (message) {
        run.changed = Date.now();
        return status(message);
      }
    }
    if (applicationFields.openMenus().length) {
      if (filler.retry.size) filler.fill(root, step);
      run.changed = Date.now();
      return status("Finish the open selection in Workday.");
    }
    if (!experience && !review) filler.fill(root, step, ["my information", "personal information"].includes(step));
    if (filler.menu) return;
    if (filler.retry.size) return status("Open remaining dropdowns for saved choices, then review this page.");
    if (filler.pending) return status("Waiting for the selected answers to be confirmed.");
    if (filler.unmatched) return status("Review the dropdowns or choices Workday did not confirm.");
    if (settings.automatic && !run.fillOnly) {
      const box = terms(root).find(el => !selected(el));
      if (box) {
        if (available(box) && !run.gates.has(box)) {
          run.gates.add(box);
          run.changed = Date.now();
          box.click();
        }
        return status("Check that Workday accepted the application terms and conditions.");
      }
    }
    if (hasErrors()) {
      run.changed = Date.now();
      return status("Resolve the validation message in Workday before continuing.");
    }
    const missing = missingRequired();
    if (missing.length) {
      run.changed = Date.now();
      return status("Complete these fields in Workday — " + missing.slice(0, 4).join(", ") + ".");
    }
    const action = actionFor(step, root);
    if (!action) {
      run.lastAction = null;
      return status(review ? "Review your application and submit it in Workday." :
        "Filled " + filler.count + " fields. Review this step and continue in Workday.");
    }
    const { button, submit } = action;
    if (run.lastAction !== button || run.lastText !== button.innerText) {
      run.lastAction = button;
      run.lastText = button.innerText;
      run.changed = Date.now();
    }
    const pageKey = stage + "|" + submit;
    if (run.advanced.has(pageKey)) return status("Waiting for Workday. Check the page if it does not advance.");
    if (Date.now() - Math.max(run.changed, filler.changed) < 1800)
      return status(submit ? "Checking this page before automatic Submit." : "Checking this step before Save and Continue.");
    run.advanced.add(pageKey);
    if (submit) {
      const current = run;
      current.submitStarted = run.changed;
      submitOnce(current, step, button).catch(() => {
        if (current === run) status("Could not verify the submission attempt. Check Workday before trying again.");
      });
    } else button.click();
  }

  // Give manual edits time to validate. Never recheck a box the applicant changed.
  for (const type of ["input", "change", "click"]) {
    document.addEventListener(type, event => {
      if (!run || !event.isTrusted || !(event.target instanceof Element) || !run.root?.contains(event.target)) return;
      run.changed = Date.now();
      const box = event.target.closest('input[type=checkbox],[role=checkbox]');
      if (box) run.gates.add(box);
      if (type === "change" && !run.finalStatus && run.stage) run.advanced.delete(run.stage + "|false");
      const button = event.target.closest("button");
      if (button && submitText.test(normalize(button.innerText))) stop();
    }, true);
  }

  function applicationRoot() {
    return unique(shown('[data-automation-id=applyFlowPage]')) || unique(shown("main")) || document.body;
  }

  function currentStep() {
    const known = /^(my information|my experience|application questions.*|voluntary disclosures?|self[- ]identif(?:y|ication)|personal information|additional questions|disclosures|equal employment opportunity|questionnaire|review|review (?:and|&) submit|review application)$/;
    function heading(selector) {
      const names = shown(selector).map(el => normalize(el.innerText)
        .replace(/^(?:current )?step \d+(?: of \d+)?[. :–-]+/, "")).filter(text => known.test(text));
      return unique([...new Set(names)]);
    }
    return heading('[data-automation-id=pageHeaderTitle]') || heading('[aria-current=step]') ||
      heading('[data-automation-id=applyFlowPage] h3') || heading('main h3') ||
      heading('h1,h2,[role=heading]');
  }

  answerLearning.bind(() => {
    const job = workdayJob(location.href);
    const step = currentStep();
    if (!job?.applying || stoppedJob === job.key || !step || step.startsWith("review") || step === "my experience") return;
    return { root: applicationRoot(), employer: workdayEmployer(), section: step };
  });

  function tick() {
    const job = workdayJob(location.href);
    if (run && run.key !== job?.key) stop();
    if (!job || !settings) return;
    const choices = methods.map(byId).filter(Boolean);
    if (!run && settings.automatic && job.key !== stoppedJob && (job.applying || choices.length)) start(job, false);
    const step = job.applying && currentStep();
    const login = shown('input[type=password], input[autocomplete=one-time-code], [data-automation-id=signInSubmitButton]').length;
    if (!run) {
      if (answerLearning.enabled && job.key !== stoppedJob && !login && step && !step.startsWith("review") && step !== "my experience") {
        status("Learning is on. Auto mode is off. Use Fill now to apply approved answers and saved settings.");
        notice.shadowRoot.querySelector(".fill").hidden = false;
      } else notice?.remove();
      return;
    }
    if (notice) notice.shadowRoot.querySelector(".fill").hidden = true;
    if (run.fillOnly && (login || !step || (run.page && run.page !== step))) {
      run = null;
      notice?.remove();
      return;
    }
    if (login || (!step && (byId("signInLink") ||
        shown('button, a').some(el => normalize(el.innerText) === "sign in with email")))) {
      if (settings.method === "useMyLastApplication" && job.applying) return run.signIn();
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
    if (run) run.page = "";
    if (run && !run.fromToolbar && !settings.automatic) stop();
  });
  Promise.all([chrome.storage.local.get("settings"), answerLearning.ready]).then(([result]) => {
    settings = result.settings || {};
    update();
  });
  window.setInterval(update, 600);
})();

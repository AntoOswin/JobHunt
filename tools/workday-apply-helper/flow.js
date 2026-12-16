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
      document.body.append(notice);
    }
    if (run?.page) message = workdayEmployer() + " / " + run.page + " — " + message;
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
    const missing = [];
    for (const field of shown('[required], [aria-required=true], [aria-invalid=true]')) {
      if (field.matches(":disabled")) continue;
      let empty = false;
      if (field.type === "radio") {
        empty = ![...document.getElementsByName(field.name)].some(item => item.checked);
      } else if (field.type === "checkbox") empty = !field.checked;
      else if (field.matches("select, button, [role=combobox], [data-automation-id=searchBox]")) {
        empty = !applicationFields.selected(field);
      } else if ("value" in field) empty = !field.value.trim();
      else empty = !field.querySelector('[aria-checked=true], :checked') &&
        /^(select one|select|choose one|please select|select an option|)$/.test(normalize(field.innerText));
      if (empty || field.matches(':invalid, [aria-invalid=true]')) missing.push(labelOf(field) || "required field");
    }
    return [...new Set(missing)];
  }

  function processStep(step) {
    if (step !== run.page) {
      run.page = step;
      run.filler = applicationFields.create(settings, workdayEmployer());
      run.changed = Date.now();
    }
    const filler = run.filler;
    if (filler.menu) return filler.fill(document, step);
    if (shown('[aria-busy=true],[role=progressbar]').length) {
      run.changed = Date.now();
      return status("Waiting for Workday to finish loading.");
    }
    if (shown('[role=dialog]').length) return status("Finish the open dialog in Workday.");
    if (shown('[role=listbox]').length) {
      if (filler.retry.size) filler.fill(document, step);
      return status("Finish the open selection in Workday.");
    }
    if (step.startsWith("review")) return status("Review your application and submit it in Workday.");
    const experience = step === "my experience";
    if (!experience) filler.fill(document, step, step === "my information");
    if (filler.menu) return;
    if (filler.retry.size) return status("Open remaining dropdowns for saved choices, then review this page.");
    const missing = experience ? [] : missingRequired();
    if (missing.length) return status("Complete these fields in Workday — " + missing.slice(0, 4).join(", ") + ".");
    const next = byId("bottom-navigation-next-button") ||
      unique(shown("button").filter(el => normalize(el.innerText) === "save and continue"));
    const advance = experience ? settings.automatic || settings.advance :
      step === "my information" && settings.advance && !filler.unmatched &&
      !shown('input[type=checkbox]:not(:checked), input:invalid, textarea:invalid, select:invalid').length;
    if (!advance || run.advanced.has(step) || !available(next) || normalize(next.innerText) !== "save and continue" ||
        shown('[role=alert]').some(el => el.innerText.trim())) {
      return status("Filled " + filler.count + " fields. Review this step and continue in Workday.");
    }
    if (Date.now() - Math.max(run.changed, filler.changed) < 1800) return status("Checking this step before Save and Continue.");
    run.advanced.add(step);
    next.click();
  }

  function currentStep() {
    const known = /^(my information|my experience|application questions.*|voluntary disclosures?|self[- ]identif(?:y|ication)|personal information|additional questions|disclosures|equal employment opportunity|questionnaire|review|review and submit)$/;
    function heading(selector) {
      const names = shown(selector).map(el => normalize(el.innerText)
        .replace(/^(?:current )?step \d+(?: of \d+)?[. :–-]+/, "")).filter(text => known.test(text));
      return unique([...new Set(names)]);
    }
    return heading('[data-automation-id=pageHeaderTitle]') || heading('[aria-current=step]') ||
      heading('h1,h2,[role=heading]');
  }

  answerLearning.bind(() => {
    const job = workdayJob(location.href);
    const step = currentStep();
    if (!job?.applying || stoppedJob === job.key || !step || step.startsWith("review") || step === "my experience") return;
    return { root: document.querySelector("main") || document.body, employer: workdayEmployer(), section: step };
  });

  function tick() {
    const job = workdayJob(location.href);
    if (run && run.key !== job?.key) stop();
    if (!job || !settings) return;
    const choices = methods.map(byId).filter(Boolean);
    if (!run && settings.automatic && job.key !== stoppedJob && (job.applying || choices.length)) start(job, false);
    if (!run) return;
    if (shown('input[type=password], input[autocomplete=one-time-code], [data-automation-id=signInSubmitButton], [data-automation-id=signInLink]').length ||
        shown('button, a').some(el => normalize(el.innerText) === "sign in with email")) {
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
    const step = currentStep();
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
  chrome.storage.local.get("settings").then(result => {
    settings = result.settings || {};
    update();
  });
  window.setInterval(update, 600);
})();

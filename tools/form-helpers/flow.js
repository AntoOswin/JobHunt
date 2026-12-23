(() => {
  const { normalize, shown, available, unique, create } = applicationFields;
  const title = chrome.runtime.getManifest().name;
  const greenhouse = title.startsWith("Greenhouse");
  const host = location.hostname;
  const uber = ["jobs.uber.com", "www.uber.com", "careers.uber.com"].includes(host);
  if (host === "eeho.fa.us2.oraclecloud.com" || host === "careers.oracle.com") return;

  function currentJob() {
    const url = new URL(location.href);
    const path = url.pathname;
    if (greenhouse) {
      const embedded = /^\/embed\/job_app\/?$/.test(path);
      const direct = /^\/([^/]+)\/jobs\/([^/]+)/.exec(path);
      const employer = embedded ? url.searchParams.get("for") : direct?.[1];
      const id = embedded ? url.searchParams.get("token") || url.searchParams.get("gh_jid") : direct?.[2];
      if (!employer || !id) return;
      return { key: employer + "/" + id, employer };
    }
    const ce = /\/CandidateExperience\/[^/]+\/sites\/([^/]+)\/(?:job|jobs\/preview)\/([^/]+)/i.exec(path);
    if (ce) {
      const employer = host === "fa-extu-saasfaprod1.fa.ocs.oraclecloud.com" && ce[1] === "CX_1" ?
        "akamai" : uber || (host === "iaziqy.fa.ocs.oraclecloud.com" && ce[1] === "UberCareers") ?
          "uber" : host.split(".")[0] + "/" + ce[1];
      return { key: employer + "/" + ce[2], employer };
    }
    if (uber && /\/(?:jobs|apply|careers)\/.*\d/i.test(path)) return { key: path, employer: "uber" };
  }

  function application() {
    if (greenhouse) return unique(shown("form#application-form, form#application_form, form#application, #application_form form"));
    const applying = /\/apply(?:\/|$)/i.test(location.pathname);
    if (applying) {
      const onePage = unique(shown("form.apply-flow__content-form").filter(form =>
        form.querySelector(".apply-flow-page--one-page")));
      if (onePage) return onePage;
      const section = unique(shown(".apply-flow-section"));
      if (section) return section;
    }
    const root = unique(shown("form").filter(form => form.querySelector(
      'input[id^=primary-email],input[name=firstName],.input-field-container,input[type=email],textarea,select,[role=radiogroup],input[type=radio],[role=combobox]')));
    if (root && (applying || root.querySelector('input[name=firstName],.input-field-container'))) return root;
    if (applying && shown('.input-field-container, .apply-flow-block, input[id^=primary-email], input[name=firstName]').length)
      return document.querySelector("main") || document.body;
  }

  let settings, run, panel, stopped;
  function stop() {
    stopped = run?.key;
    run = null;
    panel?.remove();
  }

  function status(message) {
    if (!panel?.isConnected) {
      panel = document.createElement("div");
      panel.id = "candidate-form-helper";
      const ui = panel.attachShadow({ mode: "open" });
      ui.innerHTML = '<style>:host{all:initial;position:fixed;bottom:18px;right:16px;z-index:2147483646;max-width:min(300px,80vw);background:white;color:#193353;border:1px solid #bbcfe3;box-shadow:0 4px 24px #17396024;padding:14px;border-radius:10px;font:14px/1.45 system-ui}p{margin:6px 0 10px;overflow-wrap:anywhere}button{font:inherit;padding:4px 12px;cursor:pointer}</style><strong></strong><p role="status"></p><button>Stop</button> <button>Settings</button>';
      ui.querySelector("strong").textContent = title;
      ui.querySelector("button").onclick = stop;
      ui.querySelector("button:last-child").onclick = () => chrome.runtime.sendMessage({ command: "settings" });
      document.body.append(panel);
    }
    const line = panel.shadowRoot.querySelector("p");
    if (line.textContent !== message) line.textContent = message;
  }

  // Akamai renders several sections under a single /section/1 URL. Its first
  // heading ("Import your profile") used to key every answer on the form.
  function sectionFor(field) {
    const section = field.closest(".apply-flow-page--one-page .apply-flow-section");
    const number = section?.dataset.sectionNumber;
    if (!number) return;
    const title = normalize(section.querySelector("h2,h3")?.textContent);
    return ["section " + number, title, title?.replace(/^job /, ""), "import your profile"].filter(Boolean);
  }

  function currentSection(root) {
    if (!greenhouse && root.querySelector(".apply-flow-page--one-page")) return "application";
    if (root.matches(".apply-flow-section")) {
      const current = shown(".apply-flow-navigation-pages__link--current")[0]?.innerText;
      return "section " + (current || location.pathname.match(/\/section\/(\d+)/)?.[1] || "application");
    }
    return greenhouse ? "application" :
      normalize(shown('[aria-current=step], .apply-flow-navigation__item--active', document)[0]?.innerText ||
        shown("h1,h2,[role=heading]", root)[0]?.innerText) || "application";
  }

  answerLearning.bind(() => {
    const job = currentJob();
    if (!job || job.key === stopped || /\/apply\/(?:email|verify|login)\/?$/i.test(location.pathname)) return;
    const root = application();
    if (!root) return;
    const section = currentSection(root);
    if (!/^(review|submit|signature|e-signature)\b/.test(section)) return { root, employer: job.employer, section, sectionFor };
  });

  function tick(toolbar = false) {
    if (!settings) return;
    const job = currentJob();
    if (run && run.key !== job?.key) stop();
    if (!job || (!toolbar && !run && (!settings.automatic || job.key === stopped))) return;
    if (toolbar || !run) run = { ...job, toolbar };
    const root = application();
    if (!root) {
      if (!greenhouse && run.toolbar && !run.opened && !location.pathname.includes("/apply")) {
        const apply = unique(shown('a,button').filter(el => available(el) &&
          normalize(el.innerText) === "apply now" && !el.closest("form")));
        if (apply) {
          run.opened = true;
          apply.click();
        }
      }
      if (run.toolbar) status("Open the application and finish any verification on the site.");
      return;
    }
    if (shown('input[type=password],input[autocomplete=one-time-code],input[id*=verificationCode i]', root).length)
      return status("Complete sign-in or verification on the site.");
    const section = currentSection(root);
    if (section !== run.section || run.root !== root) {
      run.section = section;
      run.root = root;
      run.filler = create(settings, job.employer, sectionFor);
      run.ready = Date.now() + (greenhouse ? 1800 : 500);
    }
    if (Date.now() < run.ready || shown('[aria-busy=true]', root).length) return;
    if (!/^(review|submit|signature|e-signature)\b/.test(section)) run.filler.fill(root, section);
    const unanswered = shown('[role=radiogroup]', root).filter(group =>
      !group.querySelector('[aria-checked=true],input:checked') &&
      shown('[role=radio]', group).some(option => /^(yes|no)$/.test(normalize(option.innerText))));
    let help = run.filler.retry.size ? "Open remaining dropdowns for saved choices. " : "";
    if (unanswered.length) help += unanswered.length + " Yes/No unanswered. " +
      (answerLearning.enabled ? "Answer once and approve in Learning, or check your saved rule. " :
        "Learning is off. Enable it in Settings or add an exact answer rule. ");
    status(job.employer + " / " + section + " — " + help +
      (run.filler.menu ? "Checking choices…" : "Filled " + run.filler.count + " fields. Review and continue on the site."));
  }

  chrome.runtime.onMessage.addListener((message, sender) => {
    if (sender.id === chrome.runtime.id && message.command === "start") tick(true);
  });
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area !== "local" || !changes.settings) return;
    settings = changes.settings.newValue || {};
    if (run && !run.toolbar && !settings.automatic) stop();
    else if (run) run.section = null;
  });
  chrome.storage.local.get("settings").then(result => {
    settings = result.settings || {};
    tick();
  });
  setInterval(() => tick(), 500);
})();

// Shared by all four helpers. Listen only to committed user edits on recognized applications.
(() => {
  if (globalThis.answerLearning) return;
  const { normalize, visible, labelOf, choiceInfo, profileKey, shown, unique, controls } = applicationFields;
  const prefix = "learned:";
  const rows = new Map();
  let enabled = false;
  let context;
  const keyOf = (employer, section, question, kind) =>
    prefix + JSON.stringify([normalize(employer), normalize(section), normalize(question), kind]);

  function update(key, value) {
    if (key === "learning") enabled = value === true;
    if (key.startsWith(prefix)) {
      if (value) rows.set(key, value);
      else rows.delete(key);
    }
  }
  // Never load the password vault or unrelated application settings.
  const ready = (async () => {
    const keys = (await chrome.storage.local.getKeys()).filter(key => key.startsWith(prefix));
    const values = await chrome.storage.local.get(["learning", ...keys]);
    for (const [key, value] of Object.entries(values)) update(key, value);
  })();
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === "local") for (const [key, change] of Object.entries(changes)) update(key, change.newValue);
  });

  function kindOf(field) {
    if (field.matches('[type=radio],[role=radio]')) return "radio";
    if (field.matches('[type=checkbox],[role=checkbox]')) return "checkbox";
    if (field.matches('select,button,[role=combobox],[aria-haspopup=listbox],[data-automation-id=searchBox]') ||
        field.closest(".input-field-container")?.querySelector("button.icon-dropdown-arrow")) return "menu";
    return field.type || "text";
  }

  const excluded = /password|passcode|passphrase|\bpin\b|pin.?code|one.?time|\botp|otp\b|verif(?:y|ication)|security (?:code|question|answer)|authentication|captcha|signature|e.?sign\b|full.?name|social.?security|ssn\b|tax.?id|national.?id|passport|driver.?s? license|birth|dob\b|credit.?card|card.?number|bank.?account|routing.?number|beecatcher|honeypot|login|log.?in|sign.?in|username|e.?mail|phone.?number|agree.*terms|legal.?disclaimer/i;
  function describe(field) {
    if (!enabled || !context || !field?.matches(controls) || !visible(field) || field.disabled ||
        field.closest('header,footer,nav,[role=search],[role=listbox],.apply-flow-block--apply-flow-e-signature') ||
        field.matches('[type=password],[type=hidden],[type=file],[type=email],[type=tel],[autocomplete^="cc-"]')) return;
    const page = context();
    if (!page?.root?.contains(field) || !page.employer || !page.section ||
        shown('input[type=password], input[autocomplete=one-time-code]', page.root).length) return;
    const kind = kindOf(field);
    const info = choiceInfo(field);
    let question = kind === "radio" ? info.question : kind === "checkbox" ? info.own : labelOf(field);
    if (kind === "checkbox" && info.question && info.question !== info.own) {
      question = info.question + " / " + info.own;
    }
    if (kind === "checkbox" && /^(yes|no|other)$/.test(question)) return;
    if (!question || question.length > 700 || profileKey(field) ||
        excluded.test([question, info.question, field.id, field.name, field.autocomplete, field.placeholder,
          field.getAttribute("aria-label"), field.dataset.automationId].join(" "))) return;
    return { employer: page.employer, section: page.section, question, kind };
  }

  function remember(field, value, options = []) {
    const meta = describe(field);
    if (!meta) return;
    const answer = (typeof value === "function" ? value() : value)?.trim();
    if (!answer || answer.length > 6000 || /^\d{3}-?\d{2}-?\d{4}$/.test(answer)) return;
    const { employer, section, question, kind } = meta;
    const key = keyOf(employer, section, question, kind);
    if (rows.get(key)?.answer === answer) return;
    // Each question has its own key so unrelated edits in different tabs cannot overwrite one another.
    const choices = [...new Set(options.map(s => s.trim()).filter(s => s && s.length <= 250))].slice(0, 50);
    const record = { ...meta, answer, choices, approved: false, updated: Date.now() };
    chrome.storage.local.set({ [key]: record }).catch(() => {
      console.warn("Answer library could not save a change. Check extension storage.");
    });
  }

  const optionSelector = '[role=option], [role=gridcell], [role=treeitem], [data-automation-id=promptOption]';
  function menuChoice(option, owner) {
    const list = option.closest('[role=listbox],[role=tree],[role=grid]');
    if (!owner && list?.id) {
      const id = CSS.escape(list.id);
      owner = unique(shown('[aria-controls="' + id + '"],[aria-owns="' + id + '"]').filter(el => el.matches(controls)));
    }
    if (!owner) owner = unique(shown('[aria-expanded=true]').filter(el => el.matches(controls)));
    if (!owner || kindOf(owner) !== "menu" || option.matches('[aria-disabled=true],[aria-haspopup=true]')) return;
    const choices = list ? shown(optionSelector, list).map(el => el.innerText) : [];
    remember(owner, option.innerText || option.getAttribute("aria-label"), choices);
  }

  function onEdit(event) {
    if (!enabled || !event.isTrusted || !(event.target instanceof Element)) return;
    const field = event.target;
    if (event.type === "change") {
      if (field.matches("select") && !field.multiple && field.value) {
        remember(field, field.selectedOptions[0]?.text, [...field.options].filter(el => el.value).map(el => el.text));
      } else if (field.matches('textarea,input:not([type]),input[type=text],input[type=number],input[type=url],input[type=date]') &&
                 kindOf(field) !== "menu") {
        remember(field, () => field.value);
      }
      return;
    }
    if (event.type === "keydown") {
      if (!field.hasAttribute("aria-activedescendant") || !field.matches(controls) || event.key !== "Enter") return;
      const active = document.getElementById(field.getAttribute("aria-activedescendant") || "");
      if (visible(active) && active.matches(optionSelector)) menuChoice(active, field);
      return;
    }
    const option = field.closest(optionSelector);
    if (option) return menuChoice(option);
    const choice = field.closest('input[type=checkbox],input[type=radio],[role=checkbox],[role=radio]');
    if (!choice) return;
    if (kindOf(choice) === "radio") {
      const { own, group } = choiceInfo(choice);
      if (group) remember(choice, own, shown('input[type=radio],[role=radio]', group).map(el => choiceInfo(el).own));
    } else if (choice.matches("input")) {
      remember(choice, choice.checked ? "Yes" : "No");
    } else {
      setTimeout(() => {
        if (choice.matches('[aria-checked=true],[aria-checked=false]'))
          remember(choice, choice.getAttribute("aria-checked") === "true" ? "Yes" : "No");
      }, 0);
    }
  }

  for (const name of ["click", "change", "keydown"]) document.addEventListener(name, onEdit, true);
  globalThis.answerLearning = {
    ready,
    bind(getContext) { context = getContext; },
    lookup(employer, section, question, field) {
      if (!enabled || !rows.size || !question) return;
      // Recheck the current field before reuse, including exclusions and checkbox group labels.
      const kind = kindOf(field);
      if (kind !== "checkbox" && !rows.has(keyOf(employer, section, question, kind))) return;
      const meta = describe(field);
      if (!meta || (kind === "checkbox" && question !== choiceInfo(field).own)) return;
      const row = rows.get(keyOf(employer, section, meta.question, kind));
      if (row?.approved) return row.answer;
    },
  };
})();

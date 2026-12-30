(() => {
  if (globalThis.answerLearning) return;
  const { normalize, visible, labelOf, choiceInfo, profileKey, shown, unique, controls } = applicationFields;
  const { keyOf, ignoreKey, jobSpecific, ordinary, node, button, show, eligible, approveAll } = answerLibrary;
  const rows = new Map();
  const exclusions = new Set();
  let enabled = false, routine = false, context;
  const blocked = question => !!question && (jobSpecific(question) || exclusions.has(ignoreKey(question)));
  const relevant = key => /^(learned:|excluded:|learning$|routineReuse$)/.test(key);
  function update(key, value) {
    if (key === "learning") enabled = value === true;
    if (key === "routineReuse") routine = value === true;
    if (key.startsWith("excluded:")) {
      if (value) exclusions.add(key);
      else exclusions.delete(key);
    }
    if (key.startsWith("learned:")) {
      if (value) rows.set(key, value);
      else rows.delete(key);
    }
  }
  const ready = (async () => {
    const keys = (await chrome.storage.local.getKeys()).filter(relevant);
    for (const [key, value] of Object.entries(await chrome.storage.local.get(keys))) update(key, value);
  })();
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area !== "local") return;
    for (const [key, change] of Object.entries(changes)) {
      if (relevant(key)) {
        update(key, change.newValue);
        revision++;
      }
    }
    draw();
  });

  function kindOf(field) {
    if (field.matches('[type=radio],[role=radio]')) return "radio";
    if (field.matches('[type=checkbox],[role=checkbox]')) return "checkbox";
    if (field.matches("select") || applicationFields.isMenu(field)) return "menu";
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
    const section = page.sectionFor?.(field)?.[0] || page.section;
    return { employer: page.employer, section, question, kind };
  }

  function remember(field, value, options = [], importing = false) {
    const meta = describe(field);
    if (!meta || blocked(meta.question)) return false;
    const answer = (typeof value === "function" ? value() : value)?.trim();
    if (!answer || answer.length > 6000 || /^\d{3}-?\d{2}-?\d{4}$/.test(answer)) return false;
    const key = keyOf(meta.employer, meta.section, meta.question, meta.kind);
    const prior = rows.get(key);
    if (prior?.answer === answer || (prior && importing)) return false;
    const choices = [...new Set(options.map(s => s?.trim()).filter(s => s && s.length <= 250))].slice(0, 50);
    const record = { ...meta, answer, choices, updated: Date.now() };
    record.approved = routine && !importing && ordinary(record);
    chrome.storage.local.set({ [key]: record }).catch(() => report("Could not save. Check extension storage."));
    return true;
  }

  function currentValue(field) {
    const kind = kindOf(field);
    if (kind === "radio" || kind === "checkbox") {
      if (!field.checked && field.getAttribute("aria-checked") !== "true") return;
      return kind === "radio" ? choiceInfo(field).own : "Yes";
    }
    if (field.tagName === "SELECT") return !field.multiple && field.value ? field.selectedOptions[0]?.text : "";
    if (kind !== "menu") return field.value;
    if (field.tagName === "BUTTON") return applicationFields.selected(field) ? field.innerText : "";
    const box = field.closest('[data-automation-id=multiSelectContainer],.select__control') ||
      field.closest('[class*="control" i],[data-automation-id^="formField-"],.input-field-container') || field.parentElement;
    const selected = unique(shown('[class*="single-value"],[class*="singleValue"],[data-automation-id="selectedItem"]', box));
    // The text in a searchable input can be an unfinished query.
    return selected?.innerText || ((field.readOnly || field.closest(".input-field-container")) ? field.value : "");
  }

  function importForm() {
    const page = context?.();
    if (!enabled || !page?.root) return report("Open an application section first.");
    let added = 0;
    for (const field of shown(controls, page.root)) {
      if (!describe(field)) continue;
      const choices = field.tagName === "SELECT" ? [...field.options].filter(el => el.value).map(el => el.text) : [];
      if (remember(field, () => currentValue(field), choices, true)) added++;
    }
    report(added ? "Imported " + added + " for review." : "No new answers. Existing answers, profile and excluded fields are skipped.");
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

  const promptPaths = new WeakMap();
  function watchPrompt(owner, option) {
    const box = owner?.closest('[data-automation-id=multiSelectContainer]');
    if (!box || !describe(owner)) return;
    const list = option?.closest('[data-automation-id=activeListContainer]');
    const previous = promptPaths.get(box);
    previous?.observer.disconnect();
    // Only carry a parent choice forward inside the same still-open menu.
    const path = list && previous?.list === list && !visible(previous.option) ? previous.path : [];
    const prior = currentValue(owner);
    const observer = new MutationObserver(() => {
      const control = box.querySelector("input");
      if (!control) return;
      const value = currentValue(control);
      if (value && value !== prior) {
        observer.disconnect();
        promptPaths.delete(box);
        remember(control, [...path, value].join(" > "));
      }
    });
    promptPaths.set(box, { observer, list, option, path: [...path, option?.innerText?.trim()].filter(Boolean) });
    observer.observe(box, { childList: true, subtree: true, characterData: true });
    setTimeout(() => observer.disconnect(), 1800);
  }

  const editing = new WeakSet();
  function onEdit(event) {
    if (!enabled || !event.isTrusted || !(event.target instanceof Element)) return;
    const field = event.target;
    if (event.type === "input") {
      if (field.matches("textarea,input:not([type]),input[type=text],input[type=number],input[type=url],input[type=date]") &&
          kindOf(field) !== "menu" && describe(field)) editing.add(field);
      return;
    }
    if (event.type === "focusout" || event.type === "change") {
      if (field.matches("select") && !field.multiple && field.value) {
        remember(field, field.selectedOptions[0]?.text, [...field.options].filter(el => el.value).map(el => el.text));
      } else if (editing.delete(field) || (event.type === "change" && field.matches("textarea,input") &&
          kindOf(field) !== "menu" && !field.matches('[type=checkbox],[type=radio]'))) {
        remember(field, () => field.value);
      }
      return;
    }
    if (event.type === "keydown") {
      if (event.key === "Enter" && field.closest('[data-automation-id=multiSelectContainer]')) return watchPrompt(field);
      if (!field.hasAttribute("aria-activedescendant") || !field.matches(controls) || event.key !== "Enter") return;
      const active = document.getElementById(field.getAttribute("aria-activedescendant") || "");
      if (visible(active) && active.matches(optionSelector)) menuChoice(active, field);
      return;
    }
    const option = field.closest(optionSelector);
    if (option && !applicationFields.outsideSelection(option)) return;
    // Salesforce renders its list outside the form without aria-controls. A parent
    // click can open a submenu, so learn only the value committed into the field.
    if (event.type === "pointerdown" && !option) {
      const box = field.closest('[data-automation-id=multiSelectContainer]');
      promptPaths.get(box)?.observer.disconnect();
      promptPaths.delete(box);
    }
    if (option?.closest('[data-automation-id=activeListContainer]') &&
        document.activeElement?.closest('[data-automation-id=multiSelectContainer]')) {
      if (event.type === "pointerdown") watchPrompt(document.activeElement, option);
      return;
    }
    if (event.type === "pointerdown") {
      // Some React menus unmount the list before the click reaches document.
      if (option) {
        const owner = unique(shown('[aria-expanded=true]').filter(el => el.matches(controls)));
        if (owner && describe(owner)) {
          const prior = currentValue(owner);
          setTimeout(() => {
            if (!visible(owner) || owner.getAttribute("aria-expanded") === "true") return;
            const next = currentValue(owner);
            if (next && prior !== next && normalize(next) === normalize(option.textContent)) remember(owner, next);
          }, 250);
        }
      }
      return;
    }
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

  for (const name of ["click", "input", "change", "focusout", "keydown", "pointerdown"])
    document.addEventListener(name, onEdit, true);

  // Keep the review UI separate from the employer's form and its page scripts.
  let panel, view, note, list, bulk, expanded = false, revision = 0, last = "";
  let entries = [];
  function report(text) { if (note) note.textContent = text; }
  function createPanel() {
    panel = document.createElement("div");
    panel.id = "jobhunt-learning";
    const ui = panel.attachShadow({ mode: "closed" });
    node(ui, "style", ':host{all:initial;position:fixed;left:14px;bottom:14px;z-index:2147483647;max-width:min(360px,90vw);background:#fff;color:#193753;border:1px solid #acbfd1;box-shadow:0 4px 22px #19375325;border-radius:12px;font:14px/1.45 system-ui;overflow-wrap:anywhere}button{font:inherit;padding:6px 10px;background:#edf4fb;border:1px solid #bbcfe3;border-radius:7px;margin:4px;color:#15416c;cursor:pointer}button:disabled{opacity:.55}button:first-of-type{background:#184c80;color:white}section{padding:4px 12px 12px;max-height:55vh;overflow:auto}article{border-top:1px solid #d9e4ee;padding:10px 0}small{display:block;color:#53708a}p{margin:5px 0;white-space:pre-wrap}');
    view = button(ui, "Learning", () => { expanded = !expanded; last = ""; draw(); });
    const section = node(ui, "section");
    button(section, "Import from current application", importForm);
    bulk = button(section, "Approve all eligible", () => approveAll(entries));
    note = node(section, "p");
    list = node(section, "div");
    document.body.append(panel);
  }
  function draw() {
    const page = enabled && context?.();
    if (!page?.root || !visible(page.root) || shown('input[type=password],input[autocomplete=one-time-code]', page.root).length) {
      if (panel) panel.remove();
      panel = null;
      last = "";
      expanded = false;
      return;
    }
    const sections = new Set([page.section]);
    if (page.sectionFor) {
      for (const block of shown(".apply-flow-page--one-page .apply-flow-section", page.root))
        for (const name of page.sectionFor(block) || []) sections.add(name);
    }
    const id = JSON.stringify([page.employer, ...sections, location.pathname, revision, expanded]);
    if (id === last && panel?.isConnected) return;
    last = id;
    if (!panel?.isConnected) createPanel();
    entries = [...rows].filter(([, row]) => row.employer === page.employer && sections.has(row.section) &&
      !blocked(row.question)).sort(([, a], [, b]) => b.updated - a.updated);
    const pending = entries.filter(([, row]) => !row.approved).length;
    view.textContent = (expanded ? "Close" : "Learning") + " · " + page.employer + " · " + entries.length + " saved" +
      (pending ? " · " + pending + " to approve" : "");
    view.setAttribute("aria-expanded", String(expanded));
    list.parentElement.hidden = !expanded;
    bulk.disabled = !entries.some(([, row]) => eligible(row));
    list.replaceChildren();
    if (expanded) {
      if (!entries.length) node(list, "p", "No answers saved for this section. Import completed fields or answer a question. Profile and job-specific fields are skipped.");
      for (const [key, row] of entries) show(list, key, row, true);
    }
  }
  setInterval(draw, 850);
  globalThis.answerLearning = {
    ready,
    get enabled() { return enabled; },
    counts(employer, section) {
      let approved = 0, pending = 0;
      for (const row of rows.values()) {
        if (row.employer !== employer || row.section !== section || blocked(row.question)) continue;
        if (row.approved) approved++;
        else pending++;
      }
      return { approved, pending };
    },
    bind(getContext) { context = getContext; ready.then(draw); },
    blocked,
    lookup(employer, sections, question, field) {
      if (!enabled || !rows.size || !question || blocked(question)) return;
      const kind = kindOf(field);
      if (kind !== "checkbox" && !sections.some(section => rows.has(keyOf(employer, section, question, kind)) ||
          rows.has(keyOf("*", section, question, kind)))) return;
      const meta = describe(field);
      if (!meta || blocked(meta.question) || (kind === "checkbox" && question !== choiceInfo(field).own)) return;
      // A local correction awaiting review must also suspend any global fallback.
      const row = sections.map(section => rows.get(keyOf(employer, section, meta.question, kind))).find(Boolean) ||
        rows.get(keyOf("*", meta.section, meta.question, kind));
      if (row?.approved && !(row.employer === "*" && answerLibrary.individual(row))) return row.answer;
      if (row && kind === "menu") return null;
    },
  };
})();

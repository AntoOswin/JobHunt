globalThis.applicationFields ??= (() => {
  const normalize = value => (value || "").replace(/\s+/g, " ").trim().replace(/\s*[:*]+\s*$/, "").toLowerCase();
  const visible = element => element?.isConnected && element.getClientRects().length > 0 &&
    !element.closest('[hidden], [inert], [aria-hidden=true]') && getComputedStyle(element).visibility === "visible";
  const available = element => visible(element) && !element.matches(":disabled, [aria-disabled=true], [readonly]");
  const shown = (selector, root = document) => [...root.querySelectorAll(selector)].filter(visible);
  const unique = items => items.length === 1 ? items[0] : null;
  const fieldNames = {
    firstName: ["First Name", "first_name", "firstName", "Given Name", "Given Name(s)", "legalNameSection_firstName"],
    lastName: ["Last Name", "last_name", "lastName", "Family Name", "Family Name(s)", "Surname", "legalNameSection_lastName"],
    email: ["Email", "Email Address", "emailAddress"],
    phone: ["Phone Number", "Phone", "mobileNumber", "phone-number", "phoneNumber", "phone-number-input"],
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

  function setText(field, value) {
    const prototype = field instanceof HTMLTextAreaElement ? HTMLTextAreaElement.prototype : HTMLInputElement.prototype;
    Object.getOwnPropertyDescriptor(prototype, "value").set.call(field, value);
    field.dispatchEvent(new Event("input", { bubbles: true }));
    field.dispatchEvent(new Event("change", { bubbles: true }));
    field.blur();
  }

  function textOf(label) {
    if (!label) return "";
    const copy = label.cloneNode(true);
    copy.querySelectorAll("input, select, textarea, button, [aria-hidden=true], [role=listbox]").forEach(el => el.remove());
    return normalize(copy.textContent);
  }

  function labelled(field) {
    return normalize((field.getAttribute("aria-labelledby") || "").split(/\s+/)
      .map(id => textOf(document.getElementById(id))).join(" "));
  }

  function labelOf(field) {
    const wrapper = field.closest('[data-automation-id^="formField-"], .input-field-container, .input-wrapper, .select__container');
    return textOf(field.labels?.[0] || field.closest("label")) || textOf(wrapper?.querySelector("label, legend")) ||
      labelled(field) || normalize(field.getAttribute("aria-label"));
  }

  function profileKey(field) {
    if (field.closest('[data-automation-id*="preferredName" i], [id*="preferredName" i]')) return;
    const workdayId = field.closest('[data-automation-id^=formField-]')?.dataset.automationId
      .replace(/^formField-/, "").split("--").pop();
    const values = [workdayId, field.dataset.automationId, field.id, field.name, labelOf(field)];
    return unique([...new Set(values.map(name => aliases.get(normalize(name))).filter(Boolean))]);
  }

  function saved(settings, employer, sections, label) {
    if (!label) return;
    let best = -1, value;
    for (const row of settings.answers || []) {
      if (normalize(row.question) !== label || (row.employer && normalize(row.employer) !== normalize(employer)) ||
          (row.section && !sections.includes(normalize(row.section)))) continue;
      const score = (row.employer ? 2 : 0) + (row.section ? 1 : 0);
      if (score === best && row.answer !== value) value = null;
      if (score > best) {
        best = score;
        value = row.answer;
      }
    }
    return value;
  }

  const choices = value => value.split("|").map(normalize).filter(Boolean);
  const placeholder = text => /^(?:[-– ]*|(?:please )?(?:select|choose)(?: one| an option| a value| a selection)?(?:\.{3}|…)?|search(?:\.{3}|…)?)$/.test(normalize(text));
  const selected = field => {
    if (field.tagName === "SELECT") return field.value && !placeholder(field.selectedOptions[0]?.text);
    if (field.tagName === "BUTTON") return !placeholder(field.innerText);
    const container = field.closest('.select__control, [data-automation-id=multiSelectContainer], [data-automation-id^="formField-"]') ||
      field.closest('[class*="control" i], .select__container') || field.parentElement;
    return field.value || container.querySelector('[class*="singleValue"], [class*="single-value"], [class*="multiValue"], [class*="multi-value"], [data-automation-id="selectedItem"], [data-automation-id="selectedItemList"] [role=listitem]');
  };

  function preferred(options, value, name) {
    for (const choice of choices(value)) {
      const matches = options.filter(option => normalize(name(option)) === choice);
      if (matches.length) return unique(matches);
    }
  }

  function choiceInfo(field) {
    const group = field.closest('fieldset, [role=radiogroup], [role=group], [data-automation-id^="formField-"]');
    const wrapper = group?.closest('[data-automation-id^="formField-"]');
    const question = group && (textOf(group.querySelector("legend")) || labelled(group) ||
      normalize(group.getAttribute("aria-label")) || textOf(wrapper?.querySelector("label")) ||
      textOf(group.querySelector("label:not([for])")));
    const external = group?.id && document.querySelector('label[for="' + CSS.escape(group.id) + '"]');
    const own = field.matches('[role=radio]:not(input),[role=checkbox]:not(input)') ?
      normalize(field.getAttribute("aria-label") || field.innerText) || labelOf(field) : labelOf(field);
    return { group, question: question || textOf(external), own };
  }

  const checked = item => item.checked || item.getAttribute("aria-checked") === "true";
  function checkChoice(field, answer) {
    const { group, question, own } = choiceInfo(field);
    const radios = field.matches('input[type=radio],[role=radio]');
    const value = answer(question, field);
    if (checked(field) || field.querySelector('input[type=checkbox], input[type=radio]')) return false;
    if (radios) {
      if (!value || !group) return false;
      const options = shown('input[type=radio],[role=radio]', group).filter(item => !field.name || item.name === field.name);
      if (options.some(checked) || preferred(options, value, el => choiceInfo(el).own) !== field) return false;
    } else {
      const single = answer(own, field);
      if (single !== undefined ? !/^(yes|true|checked)$/i.test(single) : !value || !own ||
          !value.split(";").map(normalize).includes(own)) return false;
    }
    field.click();
    return true;
  }

  // Workday presents already-selected values (even a phone prefix) as a permanent listbox.
  const outsideSelection = el => !el.closest('[data-automation-id=selectedItemList],[data-automation-id=selectedItem]');
  const openMenus = () => shown('[role=listbox], [role=tree], [data-automation-id=promptOption]').filter(outsideSelection);
  const workdayPrompt = '[data-automation-id=multiSelectContainer] input';
  const isMenu = field => field.matches('button,[role=combobox],[aria-haspopup=listbox],[data-automation-id=searchBox],' + workdayPrompt) ||
    !!field.closest(".input-field-container")?.querySelector("button.icon-dropdown-arrow");
  function openMenu(field, arrow) {
    if (arrow) return arrow.click();
    if (field.tagName === "BUTTON") return field.click();
    if (field.closest(".select__control") || field.matches('[aria-describedby*="react-select-"]')) {
      // Greenhouse opens on the input's pointer sequence, not a flyout button click.
      field.scrollIntoView({ block: "nearest" });
      const rect = field.getBoundingClientRect();
      for (const type of ["pointerdown", "mousedown", "pointerup", "mouseup", "click"]) {
        if (type === "pointerup") field.focus({ preventScroll: true });
        const EventType = type.startsWith("pointer") ? PointerEvent : MouseEvent;
        field.dispatchEvent(new EventType(type, {
          pointerType: "mouse", view: window, clientX: rect.left + 2, clientY: rect.top + 2,
          bubbles: true, cancelable: true, composed: true, button: 0, buttons: type.endsWith("down") ? 1 : 0, detail: 1,
        }));
      }
      return;
    }
    field.focus();
    field.dispatchEvent(new MouseEvent("mousedown", { bubbles: true, cancelable: true, button: 0 }));
    if (field.getAttribute("aria-expanded") !== "true" && !openMenus().length) field.click();
    if (field.getAttribute("aria-expanded") !== "true" && !openMenus().length)
      field.dispatchEvent(new KeyboardEvent("keydown", { key: "ArrowDown", bubbles: true }));
  }

  function menuOptions(field) {
    const id = field.getAttribute("aria-controls") || field.getAttribute("aria-owns");
    const target = id && document.getElementById(id);
    const list = visible(target) && outsideSelection(target) ? target :
      unique(shown('[role=listbox], [role=tree], [role=grid]').filter(outsideSelection));
    const items = list ? shown('[role=option], [role=row], [role=gridcell], [role=treeitem], [data-automation-id=promptOption]', list)
      : shown('[data-automation-id=promptOption]').filter(outsideSelection);
    return items.filter(item => available(item) && !items.some(other => item !== other && item.contains(other)));
  }

  // Process one open menu at a time. Re-query after each asynchronous level.
  function finishMenu(state) {
    const menu = state.menu;
    const { field, paths } = menu;
    if (!visible(field)) {
      state.menu = null;
      return;
    }
    if (menu.chosen) {
      const selection = selected(field);
      const text = selection instanceof Element ? selection.innerText :
        field.tagName === "BUTTON" ? field.innerText : field.value;
      if (selection && normalize(text) === menu.chosen) {
        state.count++;
        state.retry.delete(field);
        state.menu = null;
        return;
      }
      if (Date.now() - menu.opened < 1500) return;
      state.unmatched++;
      state.menu = null;
      return;
    }
    if (field.matches("input") && field.value) {
      state.menu = null;
      return;
    }
    const options = menuOptions(field);
    for (const [first, ...rest] of paths) {
      const matches = options.filter(el => normalize(el.innerText || el.getAttribute("aria-label")) === first);
      if (!matches.length) continue;
      if (matches.length !== 1) break;
      if (rest.length) {
        menu.paths = paths.filter(path => path[0] === first && path.length > 1).map(path => path.slice(1));
        menu.opened = Date.now();
      } else {
        menu.chosen = first;
        menu.opened = Date.now();
      }
      matches[0].click();
      state.changed = Date.now();
      return;
    }
    const closed = field.getAttribute("aria-expanded") === "false" && !options.length;
    if (Date.now() - menu.opened < (closed ? 900 : 2300)) return;
    // Server-rendered fields can appear before their event handlers are bound.
    if (closed && !menu.manual && !menu.retried && !selected(field) && !openMenus().length &&
        (field.closest(".select__control") || field.matches("button[aria-haspopup=listbox]"))) {
      menu.retried = true;
      menu.opened = Date.now();
      openMenu(field);
      return;
    }
    state.menu = null;
    if (menu.manual) return;
    if (closed) state.retry.set(field, paths);
    field.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
    field.blur();
    state.unmatched++;
  }

  const controls = [
    workdayPrompt, 'input:not([type])', 'input:is([type=text],[type=number],[type=date],[type=email],[type=url],[type=tel])',
    'input[type=checkbox]', 'input[type=radio]', 'textarea', 'select', 'button[aria-haspopup=listbox]',
    'button[role=combobox]', 'input[role=combobox]', 'input[aria-haspopup=listbox]', 'input[data-automation-id=searchBox]',
    '[role=checkbox]:not(input)', '[role=radio]:not(input)',
  ].join(",");
  function create(settings, employer, sectionFor) {
    const touched = new WeakSet();
    const pending = new Map();
    const state = { menu: null, count: 0, unmatched: 0, changed: Date.now(), retry: new Map(),
      get pending() { return pending.size; } };
    function fill(scope, step, profile = true) {
      for (const [choice, started] of pending) {
        if (checked(choice)) state.count++;
        else if (Date.now() - started < 1200) continue;
        else state.unmatched++;
        pending.delete(choice);
      }
      if (state.menu) return finishMenu(state);
      // Some widgets open only after the applicant interacts with them.
      for (const [field, paths] of state.retry) {
        if (!visible(field) || selected(field)) {
          state.retry.delete(field);
        } else if (field.getAttribute("aria-expanded") === "true" &&
                   visible(document.getElementById(field.getAttribute("aria-controls")))) {
          state.retry.delete(field);
          state.menu = { field, paths, manual: true, opened: Date.now() };
          return finishMenu(state);
        }
      }
      if (openMenus().length) return;
      const answer = (label, field) => {
        if (answerLearning.blocked(label)) return null;
        const sections = sectionFor?.(field) || [normalize(step)];
        const explicit = saved(settings, employer, sections, label);
        return explicit === undefined ? answerLearning.lookup(employer, sections, label, field) : explicit;
      };
      const fields = shown(controls, scope).filter(field => !field.matches(':disabled, [aria-disabled=true], [type=password], [autocomplete=one-time-code]') &&
        outsideSelection(field) && !field.closest('header,nav,footer,[role=listbox],[role=search], [hidden], [inert]') &&
        !/password|verification code|one.time.code|signature|e-sign|captcha|beecatcher|honeypot/i.test([field.id, field.name, labelOf(field)].join(" ")));
      const keys = fields.map(profileKey);
      for (const [index, field] of fields.entries()) {
        if (touched.has(field) || !visible(field) || field === document.activeElement) continue;
        if (field.matches('[type=checkbox],[type=radio],[role=checkbox],[role=radio]')) {
          if (checkChoice(field, answer)) {
            touched.add(field);
            if (checked(field)) state.count++;
            else pending.set(field, Date.now());
            state.changed = Date.now();
          }
          continue;
        }
        let value = answer(labelOf(field), field);
        const key = keys[index];
        if (value === undefined && profile && key && keys.indexOf(key) === keys.lastIndexOf(key)) value = settings[key];
        if (!value) continue;
        const arrow = field.closest(".input-field-container")?.querySelector("button.icon-dropdown-arrow");
        const dropdown = isMenu(field);
        if (!dropdown && field.readOnly) continue;
        if (dropdown || field.tagName === "SELECT") {
          if (selected(field)) continue;
          if (dropdown) {
            if (openMenus().length) continue;
            touched.add(field);
            state.menu = { field, paths: choices(value).map(choice => choice.split(/\s*>\s*/)), opened: Date.now() };
            openMenu(field, arrow);
            return;
          }
          const option = preferred([...field.options].filter(el => !el.matches(":disabled")), value, el => el.text);
          if (!option) continue; // Options can arrive after the control.
          field.value = option.value;
          field.dispatchEvent(new Event("input", { bubbles: true }));
          field.dispatchEvent(new Event("change", { bubbles: true }));
        } else {
          if (field.value || (field.maxLength >= 0 && field.maxLength < value.length)) continue;
          setText(field, value);
        }
        touched.add(field);
        state.changed = Date.now();
        state.count++;
      }
    }
    return Object.assign(state, { fill });
  }
  return { create, saved, isMenu, openMenus, outsideSelection, visible, available, unique, normalize, shown, labelOf, setText, selected, choiceInfo, profileKey, controls };
})();

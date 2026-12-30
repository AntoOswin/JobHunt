// Workday search prompts keep typed text in an input and the actual choice in a separate chip.
function workdayReferral(settings, employer, step) {
  const { shown, unique, normalize, labelOf, available, outsideSelection } = applicationFields;
  const boxSelector = "[data-automation-id=multiSelectContainer]";
  const selector = '[data-automation-id=multiSelectContainer] input, input[data-automation-id=searchBox], input[role=combobox], input[type=search], input[id="source--source"], [data-automation-id=formField-source] input';
  const question = field => /^how did you hear about us\s*\??$/.test(labelOf(field)) ||
    field.id === "source--source" || !!field.closest('[data-automation-id=formField-source]');
  let search, failed, counted;

  function type(field, text) {
    Object.getOwnPropertyDescriptor(HTMLInputElement.prototype, "value").set.call(field, text);
    field.dispatchEvent(new InputEvent("input", { bubbles: true, inputType: "insertText", data: text }));
    field.dispatchEvent(new KeyboardEvent("keyup", { key: text.slice(-1), bubbles: true }));
  }

  function start(field, choices) {
    const [choice, ...remaining] = choices;
    const query = normalize(choice) === "linkedin" ? "link" : choice;
    search = { choice, remaining, query, since: Date.now(), box: field.closest(boxSelector) };
    field.focus();
    if (!applicationFields.openMenus().length) field.click();
    type(field, query);
  }

  function results(field) {
    const id = field.getAttribute("aria-controls") || field.getAttribute("aria-owns");
    const menu = id && document.getElementById(id);
    const list = applicationFields.visible(menu) && outsideSelection(menu) ? menu :
      unique(shown('[data-automation-id=activeListContainer], [role=listbox], [role=tree]').filter(outsideSelection));
    const rows = list ? shown('[role=option],[role=treeitem],[role=row],[data-automation-id=promptOption]', list) :
      shown('[data-automation-id=promptOption]').filter(outsideSelection);
    return rows.filter(el => available(el) && !rows.some(other => other !== el && el.contains(other)) &&
      !el.closest('[aria-disabled=true],[aria-haspopup=true],[aria-expanded=false]'));
  }

  return function check(root, filler) {
    const inputs = shown(selector, root).filter(question);
    if (!inputs.length && !search) return "";
    const field = unique(inputs);
    if (inputs.length > 1) return "Check the referral fields in Workday.";
    const box = field?.closest('[data-automation-id^="formField-"]') || field?.closest(boxSelector) ||
      field?.parentElement || root.querySelector('[data-automation-id=formField-source]') || search.box;
    if (!box?.isConnected) return "Check the referral field in Workday.";
    const chip = unique(shown('[data-automation-id=selectedItem], [data-automation-id=selectedItemList] [role=listitem]', box)
      .filter(el => !el.querySelector('[data-automation-id=selectedItem]')));
    if (chip) {
      if (search?.clicked && !counted) {
        const text = chip.querySelector('[data-automation-id=promptOption]')?.innerText || chip.innerText;
        if (normalize(text) !== normalize(search.choice)) return "Check the selected referral source in Workday.";
        filler.count++;
        filler.changed = Date.now();
      }
      counted = true;
      search = null;
      return "";
    }
    if (!field || failed || counted) return "Select How Did You Hear About Us? in Workday to continue.";
    if (!search) {
      const label = labelOf(field) || "how did you hear about us?";
      if (answerLearning.blocked(label)) return field.value ? "Select a referral search result in Workday." : "";
      const manual = applicationFields.saved(settings, employer, [step], label);
      let value = manual === undefined ? answerLearning.lookup(employer, [step], label, field) : manual;
      if (value === undefined) value = settings.referralSource ?? "LinkedIn";
      // Preserve configured category paths, which the regular menu engine can follow.
      if (!value || value.includes(">")) return field.value ? "Select a referral search result in Workday." : "";
      const choices = value.split("|").map(choice => choice.trim()).filter(Boolean);
      if (!choices.length) return "";
      if (!available(field)) return "Waiting for the referral search field.";
      // Some employers autofocus the empty search box and open its category list on entry.
      if (field.value || (applicationFields.openMenus().length && document.activeElement !== field))
        return "Finish selecting the referral source in Workday.";
      start(field, choices);
    } else {
      const elapsed = Date.now() - search.since;
      if (!search.clicked && normalize(field.value) !== normalize(search.query)) {
        failed = true;
        return "Finish selecting the referral source in Workday.";
      }
      const options = results(field);
      const matches = options.filter(el => normalize(el.innerText) === normalize(search.choice));
      if (!search.clicked && matches.length === 1) {
        search.clicked = true;
        search.since = Date.now();
        matches[0].click();
      } else if (elapsed >= 3500 || matches.length > 1) {
        if (!search.clicked && !matches.length && search.remaining.length) {
          start(field, search.remaining);
        } else {
          failed = true;
          if (!search.clicked && field.value === search.query) {
            type(field, "");
            field.dispatchEvent(new KeyboardEvent("keydown", { key: "Escape", bubbles: true }));
            field.blur();
          }
          return "Workday did not confirm a unique referral source. Please choose one.";
        }
      }
    }
    return "Searching for the saved referral source and checking Workday’s selection.";
  };
}

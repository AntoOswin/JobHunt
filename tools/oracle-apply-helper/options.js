const form = document.querySelector("form");
const status = document.getElementById("status");
const autoScript = "oracle-auto-mode";
const origins = Object.keys(oracleJobPrefixes).map((origin) => origin + "/*");

for (const choice of oracleRaceChoices) {
  const label = document.createElement("label");
  const checkbox = document.createElement("input");
  checkbox.type = "checkbox";
  checkbox.name = "race";
  checkbox.value = choice;
  label.className = "check";
  label.append(checkbox, choice);
  document.getElementById("race-choices").append(label);
}
const raceInputs = [...form.querySelectorAll('[name="race"]')];

for (const [field, choices] of Object.entries(oracleDisclosureOptions)) {
  for (const choice of choices) form.elements[field].add(new Option(choice, choice));
}

async function initialize() {
  const settings = await oracleSettings();
  for (const key of ["email", "ethnicity", "fullName"]) form.elements[key].value = settings[key] ?? "";
  for (const [field, choices] of Object.entries(oracleDisclosureOptions)) {
    const saved = settings[field]?.trim().toLowerCase();
    form.elements[field].value = choices.find((choice) => choice.toLowerCase() === saved) ?? "";
  }
  for (const checkbox of raceInputs) {
    checkbox.checked = Boolean(settings.useRaces && settings.races?.includes(checkbox.value));
  }
  form.elements.autoMode.checked = Boolean(settings.autoMode) && await chrome.permissions.contains({ origins });
  form.elements.autoRequestCode.checked = Boolean(settings.autoRequestCode);
  form.elements.autoSubmit.checked = Boolean(settings.autoSubmit);
  updateAutoOptions();
  form.querySelector('[type="submit"]').disabled = false;
}

function updateAutoOptions() {
  const { autoMode, autoRequestCode, autoSubmit, email, fullName } = form.elements;
  for (const option of [autoRequestCode, autoSubmit]) {
    option.disabled = !autoMode.checked;
    if (option.disabled) option.checked = false;
  }
  email.required = autoRequestCode.checked;
  fullName.required = autoSubmit.checked;
  fullName.setCustomValidity("");
}

for (const field of ["autoMode", "autoRequestCode", "autoSubmit"]) {
  form.elements[field].addEventListener("change", updateAutoOptions);
}
form.elements.fullName.addEventListener("input", () => form.elements.fullName.setCustomValidity(""));

async function configureAutoMode(enabled) {
  if (enabled && !await chrome.permissions.request({ origins })) return false;
  const [registered] = await chrome.scripting.getRegisteredContentScripts({ ids: [autoScript] });
  if (enabled && !registered) {
    await chrome.scripting.registerContentScripts([{
      id: autoScript,
      matches: Object.entries(oracleJobPrefixes).map(([origin, prefix]) => origin + prefix + "*"),
      js: ["oracle.js", "fields.js", "library.js", "learning.js", "oracle-learning.js", "flow.js", "auto.js"],
      runAt: "document_idle",
    }]);
  }
  if (!enabled && registered) {
    await chrome.scripting.unregisterContentScripts({ ids: [autoScript] });
    // Disabling the script succeeds even when Chrome manages the site grant separately.
    if (!(await chrome.storage.local.get("learning")).learning)
      await chrome.permissions.remove({ origins }).catch(() => false);
  }
  return enabled;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const values = new FormData(form);
  const requestedAutoSubmit = values.has("autoSubmit");
  const fullName = values.get("fullName").trim();
  if (requestedAutoSubmit && !fullName) {
    form.elements.fullName.setCustomValidity("Enter your full name to sign and submit in Auto mode.");
    form.elements.fullName.reportValidity();
    return;
  }
  const races = values.getAll("race");
  const settings = {
    email: values.get("email").trim(),
    fullName,
    ethnicity: values.get("ethnicity"),
    useRaces: races.length > 0,
    races,
    gender: values.get("gender"),
    veteran: values.get("veteran"),
    disability: values.get("disability"),
  };
  const requestedAutoMode = values.has("autoMode");
  const save = form.querySelector('[type="submit"]');
  save.disabled = true;
  try {
    settings.autoMode = await configureAutoMode(requestedAutoMode);
    settings.autoRequestCode = settings.autoMode && values.has("autoRequestCode");
    settings.autoSubmit = settings.autoMode && requestedAutoSubmit;
    await chrome.storage.local.set({ settings });
    form.elements.autoMode.checked = settings.autoMode;
    form.elements.autoRequestCode.checked = settings.autoRequestCode;
    form.elements.autoSubmit.checked = settings.autoSubmit;
    updateAutoOptions();
    status.textContent = requestedAutoMode && !settings.autoMode ?
      "Choices saved. Allow Oracle site access to turn on Auto mode." : "Saved in this Chrome profile.";
  } catch {
    status.textContent = "Chrome could not save the applicant settings.";
  } finally {
    save.disabled = false;
  }
});

initialize().catch(() => {
  status.textContent = "Chrome could not read the applicant settings.";
});

// Observing questions must never start an application or enable Auto Submit.
globalThis.configureLearning = async enabled => {
  const id = "oracle-learning";
  if (enabled && !await chrome.permissions.request({ origins })) return false;
  const [registered] = await chrome.scripting.getRegisteredContentScripts({ ids: [id] });
  if (enabled && !registered) {
    await chrome.scripting.registerContentScripts([{
      id,
      matches: Object.entries(oracleJobPrefixes).map(([origin, prefix]) => origin + prefix + "*"),
      js: ["oracle.js", "fields.js", "library.js", "learning.js", "oracle-learning.js"],
      runAt: "document_idle",
    }]);
  } else if (!enabled && registered) {
    await chrome.scripting.unregisterContentScripts({ ids: [id] });
    if (!(await chrome.storage.local.get("settings")).settings?.autoMode)
      await chrome.permissions.remove({ origins }).catch(() => false);
  }
  return true;
};

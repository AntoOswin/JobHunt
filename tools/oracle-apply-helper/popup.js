const form = document.querySelector("form");
const status = document.getElementById("status");
const actions = [...document.querySelectorAll("[data-command]")];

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

async function savedSettings() {
  const { settings } = await chrome.storage.local.get("settings");
  return settings ?? {};
}

async function initialize() {
  const settings = await savedSettings();
  for (const key of ["email", "ethnicity", "gender", "veteran"]) {
    form.elements.namedItem(key).value = settings[key] ?? "";
  }
  form.elements.useRaces.checked = Boolean(settings.useRaces);
  for (const checkbox of form.querySelectorAll('[name="race"]')) {
    checkbox.checked = (settings.races ?? []).includes(checkbox.value);
  }
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  const values = new FormData(form);
  const settings = {
    email: values.get("email").trim(),
    ethnicity: values.get("ethnicity"),
    useRaces: values.has("useRaces"),
    races: values.getAll("race"),
    gender: values.get("gender").trim(),
    veteran: values.get("veteran").trim(),
  };
  try {
    await chrome.storage.local.set({ settings });
    status.textContent = "Saved in this Chrome profile.";
  } catch {
    status.textContent = "Chrome could not save the applicant settings.";
  }
});

for (const action of actions) {
  action.addEventListener("click", async () => {
    for (const button of actions) button.disabled = true;
    status.textContent = "Checking the active Oracle tab…";
    try {
      const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
      const job = tab?.url && oracleJob(tab.url);
      if (!job) {
        status.textContent = "Open an Oracle job or application tab first.";
        return;
      }
      const settings = await savedSettings();
      await chrome.scripting.executeScript({
        target: { tabId: tab.id },
        files: ["oracle.js", "flow.js"],
      });
      const result = await chrome.tabs.sendMessage(tab.id, {
        command: action.dataset.command,
        origin: job.origin,
        jobId: job.id,
        settings,
      });
      status.textContent = result.message;
    } catch {
      status.textContent = "Chrome could not reach the Oracle page. Open the helper again on the current application tab.";
    } finally {
      for (const button of actions) button.disabled = false;
    }
  });
}

initialize().catch(() => {
  status.textContent = "Chrome could not read the applicant settings.";
});

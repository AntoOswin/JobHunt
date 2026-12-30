const form = document.querySelector("form");
const statusLine = document.querySelector("[role=status]");
const save = form.querySelector("[type=submit]");
const answers = document.getElementById("answers");

function addAnswer(question = "", answer = "", employer = "", section = "") {
  const row = document.createElement("div");
  row.className = "answer";
  row.innerHTML = '<label>Question<input required></label><label>Answer<textarea required rows="2"></textarea></label><label>Employer<input placeholder="All employers"></label><label>Section<input placeholder="All sections"></label><button type="button">Remove</button>';
  const fields = row.querySelectorAll("input, textarea");
  fields[0].value = question;
  fields[1].value = answer;
  fields[2].value = employer;
  fields[3].value = section;
  row.querySelector("button").onclick = () => row.remove();
  answers.append(row);
}

document.getElementById("add").onclick = () => addAnswer();

async function loadSettings() {
  const { settings = {} } = await chrome.storage.local.get("settings");
  for (const control of form.querySelectorAll("[name]")) {
    if (control.type === "checkbox") control.checked = Boolean(settings[control.name]);
    else control.value = settings[control.name] ?? control.defaultValue ?? "";
  }
  for (const pair of settings.answers || []) addAnswer(pair.question, pair.answer, pair.employer, pair.section);
  save.disabled = false;
}

form.onsubmit = async (event) => {
  event.preventDefault();
  const settings = { answers: [] };
  for (const control of form.querySelectorAll("[name]")) {
    settings[control.name] = control.type === "checkbox" ? control.checked : control.value.trim();
  }
  for (const row of answers.children) {
    const [question, answer, employer, section] = [...row.querySelectorAll("input, textarea")].map(input => input.value.trim());
    if (!question || !answer) {
      statusLine.textContent = "Complete or remove empty answers.";
      return;
    }
    settings.answers.push({ question, answer, employer, section });
  }
  save.disabled = true;
  try {
    await chrome.storage.local.set({ settings });
    statusLine.textContent = "Saved in this Chrome profile.";
  } catch {
    statusLine.textContent = "Could not save. Try again.";
  } finally {
    save.disabled = false;
  }
};

loadSettings().catch(() => { statusLine.textContent = "Could not load your settings."; });

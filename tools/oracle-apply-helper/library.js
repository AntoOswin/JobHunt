// Used in the options page and the application's isolated extension world.
(() => {
  if (globalThis.answerLibrary) return;
  const storage = chrome.storage.local;
  const normalize = s => s.replace(/\s+/g, " ").trim().replace(/\s*[:*]+\s*$/, "").toLowerCase();
  const keyOf = (...parts) => "learned:" + JSON.stringify(parts.map(normalize));
  const ignoreKey = question => "excluded:" + normalize(question);
  const jobSpecific = q => /\b(?:job|posting|position|requisition|opening|req|vacancy|reference)\s*(?:id(?:entifier)?|code|number|no\b|#)|\b(?:code|number|id)\s+(?:of|for|from|in) (?:the |this )?(?:job|posting|requisition)|\b(?:why|interest.*in).{0,70}\bthis (?:job|role|position|opening)|\bif you answered\b.{0,80}\babove\b/i.test(q);
  const sensitive = q => /gender|sex|pronoun|ethnic|race\b|racial|hispanic|latino|lgbt|orientation|disabil|medical|health|veteran|military|religio|demograph|indigenous|accommodation|citizen|visa|immigra|sponsor|authori[sz]|permit|right to work|eligible to work|legal|criminal|convict|salary|compensation|pay\b|conflict|famil|government|relationship|disclos|certif|consent|agree|attest|acknowledge|privacy|arbitrat|work.?eligibility/i.test(q);
  const individual = row => sensitive(row.question + " " + row.section);
  const ordinary = row => !individual(row) && row.answer.length <= 150 &&
    /^(source|referral source|how did you (?:hear|learn|find)|where did you (?:hear|learn|find)|preferred (?:language|contact method)|favorite language|contact preference|preferred programming language)\b/i.test(row.question);
  const eligible = row => !row.approved && !jobSpecific(row.question) && !individual(row);
  const keys = async prefix => (await storage.getKeys()).filter(key => key.startsWith(prefix));

  async function approveAll(entries) {
    const pending = entries.filter(([, row]) => eligible(row));
    if (!pending.length) return;
    const latest = await storage.get(pending.map(([key]) => key));
    const changes = {};
    for (const [key, row] of pending) {
      if (latest[key]?.updated === row.updated) changes[key] = { ...row, approved: true, updated: Date.now() };
    }
    await storage.set(changes);
  }

  async function exclude(question) {
    const q = normalize(question);
    if (!q) return;
    await storage.set({ [ignoreKey(q)]: true });
    const data = await storage.get(await keys("learned:"));
    await storage.remove(Object.keys(data).filter(key => normalize(data[key].question) === q));
  }

  function node(parent, tag, text = "") {
    const element = document.createElement(tag);
    element.textContent = text;
    parent.append(element);
    return element;
  }
  function button(parent, text, handler) {
    const el = node(parent, "button", text);
    el.type = "button";
    el.onclick = async event => {
      if (!event.isTrusted) return;
      el.disabled = true;
      try { await handler(); }
      catch { el.textContent = "Action failed. Retry"; }
      finally { el.disabled = false; }
    };
    return el;
  }

  function show(list, key, row, inline = false) {
    const card = node(list, "article");
    const blocked = jobSpecific(row.question);
    const status = blocked ? "Job-specific · reuse blocked" : row.approved ? "Approved" :
      individual(row) ? "Needs individual review" : "Needs review";
    node(card, "small", [status, row.employer === "*" ? "All employers" : row.employer, row.section, row.kind].join(" / "));
    node(card, "strong", row.question);
    let input;
    if (inline || blocked) node(card, "p", row.answer);
    else {
      input = node(card, "textarea");
      input.setAttribute("aria-label", "Answer to " + row.question);
      input.value = row.answer;
    }
    if (row.choices?.length && !inline) {
      const details = node(card, "details");
      node(details, "summary", "Observed choices");
      node(details, "div", row.choices.join(" · "));
    }
    async function change(action) {
      const current = (await storage.get(key))[key];
      if (current?.updated !== row.updated) return;
      if (action === "delete") return storage.remove(key);
      const answer = (input?.value ?? row.answer).trim();
      if (!answer) return input?.focus();
      const approved = { ...row, answer, updated: Date.now(), approved: true };
      const changes = { [key]: approved };
      if (action === "global") {
        const globalKey = keyOf("*", row.section, row.question, row.kind);
        const prior = (await storage.get(globalKey))[globalKey];
        if (prior && prior.answer !== answer && !confirm("Replace the existing answer for all employers?")) return;
        changes[globalKey] = { ...approved, employer: "*" };
      }
      await storage.set(changes);
    }
    if (!blocked && (!inline || !row.approved))
      button(card, row.approved ? "Save correction" : "Approve for reuse", () => change("approve"));
    if (!blocked && !individual(row) && row.employer !== "*" && !globalThis.oracleJob && !inline)
      button(card, "Make global", () => change("global"));
    button(card, "Exclude question", () => exclude(row.question));
    if (!inline) button(card, "Delete", () => change("delete"));
  }

  globalThis.answerLibrary = { keyOf, ignoreKey, jobSpecific, individual, ordinary, eligible, approveAll, node, button, show };
  if (location.protocol !== "chrome-extension:") return;

  const panel = node(document.querySelector("main"), "section");
  panel.id = "learning";
  node(panel, "style", '#learning{margin:28px 0;padding:18px;border:1px solid #b8c8da;border-radius:10px;background:#fff;color:#193753;font:15px/1.5 system-ui}#learning h2{font-size:19px;margin:0 0 8px}#learning input[type=checkbox]{width:auto;display:inline}#learning article{padding:16px 0;border-top:1px solid #dce5f0}#learning{overflow-wrap:anywhere}#learning textarea{display:block;width:100%;box-sizing:border-box;padding:8px;font:inherit;margin:8px 0}#learning button{font:inherit;padding:5px 10px;cursor:pointer;margin:6px 8px 0 0}#learning small{display:block;color:#426384}#learning details{margin:6px 0}#learning summary{cursor:pointer}');
  node(panel, "h2", "Learned answers");
  function checkbox(text) {
    const label = node(panel, "label");
    label.style.display = "block";
    const el = node(label, "input");
    el.type = "checkbox";
    el.disabled = true;
    label.append(" " + text);
    return el;
  }
  const toggle = checkbox("Learning Mode");
  const auto = checkbox("Automatically reuse routine answers");
  node(panel, "p", "Changes save immediately in this Chrome profile. Routine answers include referral source and language preferences. Sensitive questions need individual approval. Turning learning off pauses capture and reuse.");
  const summary = node(panel, "p");
  summary.setAttribute("aria-live", "polite");
  let entries = [];
  const bulk = button(panel, "Approve all eligible", () => approveAll(entries));
  node(panel, "p", "Global answers match the same section and field type across this helper. Employer answers take priority. Excluding a question removes learned copies and blocks matching questions across employers.");
  const ignore = node(panel, "input");
  ignore.placeholder = "Exact question to exclude";
  ignore.setAttribute("aria-label", ignore.placeholder);
  button(panel, "Add exclusion", async () => { await exclude(ignore.value); ignore.value = ""; });
  const exclusions = node(panel, "div");
  const list = node(panel, "div");
  const clear = button(panel, "Clear learned answers", async () => {
    if (confirm("Delete all learned answers in this helper, including approved answers?")) await storage.remove(await keys("learned:"));
  });
  function error() { summary.textContent = "Could not update the answer library. Refresh to retry."; }
  let version = 0;
  async function refresh() {
    const request = ++version;
    const names = (await storage.getKeys()).filter(key => /^(learned|excluded):/.test(key));
    const data = await storage.get(["learning", "routineReuse", ...names]);
    if (version !== request) return;
    toggle.checked = !!data.learning;
    toggle.disabled = false;
    auto.checked = !!data.routineReuse;
    auto.disabled = !toggle.checked;
    exclusions.replaceChildren();
    for (const key of names.filter(k => k.startsWith("excluded:"))) {
      const line = node(exclusions, "div", key.slice(9) + " ");
      button(line, "Allow again", () => storage.remove(key));
    }
    entries = Object.entries(data).filter(([key]) => key.startsWith("learned:"))
      .sort(([, a], [, b]) => a.approved - b.approved || b.updated - a.updated);
    bulk.disabled = !entries.some(([, row]) => eligible(row));
    clear.disabled = !entries.length;
    summary.textContent = entries.filter(([, row]) => !row.approved).length + " awaiting review · " +
      entries.length + " saved. Manual answer rules take priority.";
    list.replaceChildren();
    for (const [key, row] of entries) show(list, key, row);
  }
  auto.onchange = () => storage.set({ routineReuse: auto.checked }).catch(error);
  toggle.onchange = async () => {
    toggle.disabled = true;
    try {
      if (globalThis.configureLearning && !await configureLearning(toggle.checked)) {
        toggle.checked = false;
        summary.textContent = "Allow Oracle job site access to enable learning.";
        return;
      }
      await storage.set({ learning: toggle.checked });
    } catch {
      toggle.checked = !toggle.checked;
      error();
    } finally { toggle.disabled = false; }
  };
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === "local" && Object.keys(changes).some(key => /^(learned:|excluded:|learning$|routineReuse$)/.test(key)))
      refresh().catch(error);
  });
  refresh().catch(error);
})();

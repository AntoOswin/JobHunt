(() => {
  const panel = document.createElement("section");
  panel.id = "learning";
  panel.innerHTML = '<style>#learning{margin:28px 0;padding:18px;border:1px solid #b8c8da;border-radius:10px;background:#fff;color:#193753;font:15px/1.5 system-ui}#learning h2{font-size:19px;margin:0 0 8px}#learning input{width:auto;display:inline}#learning article{padding:16px 0;border-top:1px solid #dce5f0;overflow-wrap:anywhere}#learning textarea{display:block;width:100%;box-sizing:border-box;padding:8px;font:inherit;margin:8px 0}#learning button{font:inherit;padding:5px 10px;cursor:pointer;margin:6px 8px 0 0}#learning small{display:block;color:#426384}#learning details{margin:6px 0}#learning summary{cursor:pointer}</style>' +
    '<h2>Learned answers</h2><label><input type="checkbox" disabled> Learning Mode</label>' +
    '<p>Save edits on supported application forms in this Chrome profile. This can include personal answers. Approve answers here before reuse. Changes take effect immediately. Turn off to pause learning and reuse.</p>' +
    '<p aria-live="polite"></p><div></div><button type="button" disabled>Clear learned answers</button>';
  document.querySelector("main").append(panel);
  const toggle = panel.querySelector("input");
  const summary = panel.querySelector("p[aria-live]");
  const library = panel.querySelector("div");
  const clear = panel.querySelector("button");
  const keys = async () => (await chrome.storage.local.getKeys()).filter(key => key.startsWith("learned:"));

  function node(parent, tag, text) {
    const element = document.createElement(tag);
    element.textContent = text;
    parent.append(element);
    return element;
  }

  function error() { summary.textContent = "Chrome could not update the answer library. Refresh to try again."; }
  function show(key, row) {
    const card = node(library, "article", "");
    node(card, "small", [row.approved ? "Approved" : "Needs review", row.employer, row.section, row.kind].join(" / "));
    node(card, "strong", row.question);
    const input = node(card, "textarea", "");
    input.setAttribute("aria-label", "Answer to " + row.question);
    input.value = row.answer;
    if (row.choices.length) {
      const details = node(card, "details", "");
      node(details, "summary", "Observed choices");
      node(details, "div", row.choices.join(" · "));
    }
    async function change(remove) {
      const current = (await chrome.storage.local.get(key))[key];
      if (current?.updated !== row.updated) return refresh();
      if (remove) return chrome.storage.local.remove(key);
      const answer = input.value.trim();
      if (!answer) return input.focus();
      await chrome.storage.local.set({ [key]: { ...row, answer, updated: Date.now(), approved: true } });
    }
    node(card, "button", row.approved ? "Save correction" : "Approve for reuse").onclick = () => change(false).catch(error);
    node(card, "button", "Delete").onclick = () => change(true).catch(error);
  }

  async function refresh() {
    const data = await chrome.storage.local.get(["learning", ...await keys()]);
    toggle.checked = Boolean(data.learning);
    toggle.disabled = false;
    delete data.learning;
    const entries = Object.entries(data).sort(([, a], [, b]) => a.approved - b.approved || b.updated - a.updated);
    clear.disabled = !entries.length;
    summary.textContent = entries.filter(([, row]) => !row.approved).length + " awaiting review · " +
      entries.length + " saved. Manual answer rules take priority.";
    library.replaceChildren();
    for (const [key, row] of entries) show(key, row);
  }

  toggle.onchange = async () => {
    toggle.disabled = true;
    try {
      if (globalThis.configureLearning && !await configureLearning(toggle.checked)) {
        toggle.checked = false;
        summary.textContent = "Allow Oracle job site access to enable learning.";
        return;
      }
      await chrome.storage.local.set({ learning: toggle.checked });
    } catch {
      toggle.checked = !toggle.checked;
      error();
    } finally {
      toggle.disabled = false;
    }
  };
  clear.onclick = async () => {
    if (confirm("Delete all learned answers in this helper, including approved answers?")) {
      await chrome.storage.local.remove(await keys()).catch(error);
    }
  };
  chrome.storage.onChanged.addListener((changes, area) => {
    if (area === "local" && Object.keys(changes).some(key => key === "learning" || key.startsWith("learned:")))
      refresh().catch(error);
  });
  refresh().catch(error);
})();

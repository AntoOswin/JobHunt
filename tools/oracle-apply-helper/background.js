importScripts("oracle.js");

const runKey = (tabId) => "application:" + tabId;
const autoKey = (tabId, stage) => "auto:" + tabId + ":" + stage;
const submissionKey = (jobId) => "submit-attempt:" + jobId;
const starting = new Set();
const reserving = new Set();

async function sendRun(tabId, run) {
  const { settings = {} } = await chrome.storage.local.get("settings");
  await chrome.scripting.executeScript({ target: { tabId }, files: ["oracle.js", "fields.js", "library.js", "learning.js", "oracle-learning.js", "flow.js"] });
  await chrome.tabs.sendMessage(tabId, { command: "prepare", ...run, settings }, { frameId: 0 });
}

async function stopRun(tabId, runId) {
  const key = runKey(tabId);
  const { [key]: current } = await chrome.storage.session.get(key);
  if (current?.runId === runId) await chrome.storage.session.remove(key);
}

async function startRun(tab, stage = "") {
  const tabId = tab.id;
  const job = tab.url && oracleJob(tab.url);
  if (!job || starting.has(tabId)) return;
  starting.add(tabId);
  const key = runKey(tabId);
  const marker = autoKey(tabId, stage);
  let run;
  try {
    const { [key]: current, [marker]: previousAutoJob } = await chrome.storage.session.get([key, marker]);
    if (current?.expiresAt > Date.now() && current.origin === job.origin && current.jobId === job.id) return;
    const identity = job.origin + "/" + job.id;
    if (stage && (!job.applying || previousAutoJob === identity)) return;
    run = {
      origin: job.origin,
      jobId: job.id,
      runId: crypto.randomUUID(),
      expiresAt: Date.now() + 5 * 60 * 1000,
      startedBeforeReview: Boolean(stage) || !job.applying || /\/apply\/(?:email|verify|section\/1)\/?$/.test(new URL(tab.url).pathname),
    };
    await chrome.storage.session.set({ [key]: run });
    await sendRun(tabId, run);
    if (stage) await chrome.storage.session.set({ [marker]: identity });
    await chrome.action.setBadgeText({ tabId, text: "" });
    await chrome.action.setTitle({ tabId, title: "Prepare Oracle application" });
  } catch {
    if (run) await stopRun(tabId, run.runId);
    await chrome.action.setBadgeText({ tabId, text: "!" });
    await chrome.action.setTitle({ tabId, title: "Oracle page changed. Click to try again." });
  } finally {
    starting.delete(tabId);
  }
}

async function reserveCodeRequest(tabId, runId, email) {
  const key = runKey(tabId);
  if (reserving.has(key)) return false;
  reserving.add(key);
  try {
    const [{ [key]: run }, { settings }, tab] = await Promise.all([
      chrome.storage.session.get(key), chrome.storage.local.get("settings"), chrome.tabs.get(tabId),
    ]);
    const job = tab.url && oracleJob(tab.url);
    if (!run || run.runId !== runId || run.expiresAt <= Date.now() || run.codeRequested ||
        !job?.emailScreen || job.id !== run.jobId || job.origin !== run.origin ||
        !settings?.autoMode || !settings.autoRequestCode || !email || settings.email !== email) {
      return false;
    }
    await chrome.storage.session.set({ [key]: { ...run, codeRequested: true } });
    return true;
  } finally {
    reserving.delete(key);
  }
}

async function reserveSubmit(tabId, runId, fullName) {
  const key = runKey(tabId);
  const [{ [key]: run }, { settings }, tab] = await Promise.all([
    chrome.storage.session.get(key), chrome.storage.local.get("settings"), chrome.tabs.get(tabId),
  ]);
  const job = tab.url && oracleJob(tab.url);
  if (!run?.startedBeforeReview || run.runId !== runId || run.expiresAt <= Date.now()) {
    return { status: "ineligible", reason: "The automatic application run ended. Review section 3." };
  }
  if (job?.id !== run.jobId || job?.origin !== run.origin || !/\/apply\/section\/3\/?$/.test(new URL(tab.url).pathname)) {
    return { status: "ineligible", reason: "Oracle moved away from this requisition’s review page." };
  }
  if (!settings?.autoMode || !settings.autoSubmit || !fullName || settings.fullName !== fullName) {
    return { status: "ineligible", reason: "Auto mode settings changed. Review section 3 before submitting." };
  }

  const marker = submissionKey(job.id);
  if (reserving.has(marker)) return { status: "already-attempted" };
  reserving.add(marker);
  try {
    const { [marker]: attempted } = await chrome.storage.session.get(marker);
    if (attempted) return { status: "already-attempted" };
    await chrome.storage.session.set({ [marker]: true });
    return { status: "reserved" };
  } finally {
    reserving.delete(marker);
  }
}

chrome.action.onClicked.addListener((tab) => {
  return tab.url && oracleJob(tab.url) ? startRun(tab) : chrome.runtime.openOptionsPage();
});

chrome.tabs.onUpdated.addListener(async (tabId, change, tab) => {
  if (change.status !== "complete") return;
  const key = runKey(tabId);
  const { [key]: run } = await chrome.storage.session.get(key);
  if (!run) return;
  const job = tab.url && oracleJob(tab.url);
  if (run.expiresAt <= Date.now() || !job?.applying || job.id !== run.jobId || job.origin !== run.origin) {
    await stopRun(tabId, run.runId);
    return;
  }
  try {
    await sendRun(tabId, run);
  } catch {
    await stopRun(tabId, run.runId);
  }
});

chrome.tabs.onRemoved.addListener((tabId) =>
  chrome.storage.session.remove([runKey(tabId), autoKey(tabId, "email"), autoKey(tabId, "verified")]));

chrome.runtime.onMessage.addListener((message, sender, respond) => {
  if (sender.id !== chrome.runtime.id || !sender.tab || sender.frameId !== 0) return;
  if (message.command === "reserve-code") {
    reserveCodeRequest(sender.tab.id, message.runId, message.email).then(respond, () => respond(false));
    return true;
  }
  if (message.command === "reserve-submit") {
    reserveSubmit(sender.tab.id, message.runId, message.fullName)
      .then(respond, () => respond({ status: "ineligible" }));
    return true;
  }
  if (message.command === "finished") stopRun(sender.tab.id, message.runId);
  if (message.command === "auto-start" && sender.url && oracleJob(sender.url)) {
    // Oracle moves from its posting to the application with same-document navigation.
    Promise.all([chrome.storage.local.get("settings"), chrome.tabs.get(sender.tab.id)])
      .then(([{ settings }, tab]) => {
        if (!settings?.autoMode || !tab.url) return;
        const job = oracleJob(tab.url);
        const canStart = message.stage === "email" && settings.autoRequestCode && job?.emailScreen ||
          message.stage === "verified" && job?.applying;
        if (canStart) return startRun(tab, message.stage);
      }).catch(() => {});
  }
  if (message.command === "options" && sender.url && oracleJob(sender.url)) chrome.runtime.openOptionsPage();
});

// Chrome preserves dynamically registered scripts across extension updates.
chrome.runtime.onInstalled.addListener(async () => {
  const scripts = await chrome.scripting.getRegisteredContentScripts({ ids: ["oracle-learning", "oracle-auto-mode"] });
  for (const { id } of scripts) {
    const js = ["oracle.js", "fields.js", "library.js", "learning.js", "oracle-learning.js"];
    if (id === "oracle-auto-mode") js.push("flow.js", "auto.js");
    await chrome.scripting.updateContentScripts([{ id, js }]);
  }
});

importScripts("job.js");

chrome.action.onClicked.addListener(async (tab) => {
  if (!tab.url || !workdayJob(tab.url)) return chrome.runtime.openOptionsPage();
  try {
    await chrome.tabs.sendMessage(tab.id, { command: "start" }, { frameId: 0 });
    await chrome.action.setBadgeText({ tabId: tab.id, text: "" });
  } catch {
    await chrome.action.setBadgeText({ tabId: tab.id, text: "!" });
    await chrome.action.setTitle({ tabId: tab.id, title: "Refresh this Workday job and click again" });
  }
});

chrome.runtime.onMessage.addListener((message, sender) => {
  if (sender.id === chrome.runtime.id && message.command === "settings") chrome.runtime.openOptionsPage();
});

chrome.tabs.onRemoved.addListener(id => chrome.storage.session.remove("attempt-" + id));

async function signInDetails(sender, request) {
  if (sender.frameId !== 0 || !sender.tab || !sender.url) return null;
  const tab = await chrome.tabs.get(sender.tab.id);
  if (!tab.active || !tab.url || new URL(sender.url).origin !== new URL(tab.url).origin ||
      !/\/apply\/useMyLastApplication\/?$/i.test(new URL(tab.url).pathname) ||
      workdayJob(tab.url)?.key !== request.job) return null;
  const { settings } = await chrome.storage.local.get("settings");
  if (settings?.method !== "useMyLastApplication") return null;
  const { unlocked } = await chrome.storage.session.get("unlocked");
  if (!unlocked?.sites.includes(workdaySite(tab.url))) return null;
  if (request.command === "approved") return true;
  // A failed login may reload the entire document. Don't loop on that job.
  const key = "attempt-" + tab.id;
  const previous = (await chrome.storage.session.get(key))[key];
  if (previous?.job === request.job && Date.now() - previous.time < 120000) return null;
  await chrome.storage.session.set({ [key]: { job: request.job, time: Date.now() } });
  return { email: unlocked.email, password: unlocked.password };
}

chrome.runtime.onMessage.addListener((request, sender, respond) => {
  if (sender.id !== chrome.runtime.id || !["approved", "login"].includes(request.command)) return;
  signInDetails(sender, request).then(respond, () => respond(null));
  return true;
});

// Serialize the final action across reloads and duplicate tabs in this Chrome session.
const submitting = new Set();
async function reserveSubmit(sender, key) {
  if (!sender.tab || sender.frameId !== 0 || workdayJob(sender.url)?.key !== key) return "invalid";
  const marker = "submitted:" + key;
  if (submitting.has(marker)) return "duplicate";
  submitting.add(marker);
  try {
    const [tab, { settings }, prior] = await Promise.all([
      chrome.tabs.get(sender.tab.id), chrome.storage.local.get("settings"), chrome.storage.session.get(marker),
    ]);
    const job = tab.url && workdayJob(tab.url);
    if (!job?.applying || job.key !== key || !settings?.automatic) return "invalid";
    if (prior[marker]) return "duplicate";
    await chrome.storage.session.set({ [marker]: true });
    return "reserved";
  } finally {
    submitting.delete(marker);
  }
}

chrome.runtime.onMessage.addListener((request, sender, respond) => {
  if (sender.id !== chrome.runtime.id || request.command !== "reserve-submit") return;
  reserveSubmit(sender, request.job).then(respond, () => respond("invalid"));
  return true;
});

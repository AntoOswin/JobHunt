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

chrome.action.onClicked.addListener(async tab => {
  try {
    // An employer may embed the application in a cross-origin frame.
    await chrome.tabs.sendMessage(tab.id, { command: "start" });
  } catch {
    chrome.runtime.openOptionsPage();
  }
});

chrome.runtime.onMessage.addListener((message, sender) => {
  if (sender.id === chrome.runtime.id && message.command === "settings") chrome.runtime.openOptionsPage();
});

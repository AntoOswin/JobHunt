(() => {
  const started = new Set();
  const handled = new WeakSet();

  async function acknowledgeGuidance(job, button) {
    handled.add(button);
    const { settings } = await chrome.storage.local.get("settings");
    const current = oracleJob(location.href);
    if (settings?.autoMode && current?.id === job.id && !current.applying && oracleGuidanceButton() === button) {
      button.click();
    }
  }
  const observer = new MutationObserver(checkForApplication);

  function checkForApplication() {
    const job = oracleJob(location.href);
    if (!job) return;
    if (!job.applying) {
      const button = oracleGuidanceButton();
      if (button && !handled.has(button)) acknowledgeGuidance(job, button).catch(() => handled.delete(button));
      return;
    }
    const stage = job.emailScreen && oracleEmailReady() ? "email" : oracleVerifiedFirstSection() ? "verified" : "";
    const key = job.id + ":" + stage;
    if (!stage || started.has(key)) return;
    started.add(key);
    chrome.runtime.sendMessage({ command: "auto-start", stage }).catch(() => {});
  }

  observer.observe(document.documentElement, { childList: true, subtree: true, attributes: true,
    attributeFilter: ["class", "style", "hidden", "aria-hidden", "open", "disabled"] });
  checkForApplication();
})();

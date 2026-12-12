(() => {
  const started = new Set();
  const observer = new MutationObserver(checkForApplication);

  function checkForApplication() {
    const job = oracleJob(location.href);
    if (!job?.applying) return;
    const stage = job.emailScreen && oracleEmailReady() ? "email" : oracleVerifiedFirstSection() ? "verified" : "";
    const key = job.id + ":" + stage;
    if (!stage || started.has(key)) return;
    started.add(key);
    chrome.runtime.sendMessage({ command: "auto-start", stage }).catch(() => {});
  }

  observer.observe(document.documentElement, { childList: true, subtree: true, attributes: true,
    attributeFilter: ["class", "style", "hidden", "aria-hidden"] });
  checkForApplication();
})();

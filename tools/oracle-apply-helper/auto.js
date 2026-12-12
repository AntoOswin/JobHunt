(() => {
  let startedJob;
  const observer = new MutationObserver(checkForVerifiedApplication);

  function checkForVerifiedApplication() {
    const job = oracleJob(location.href);
    if (!job?.applying || job.id === startedJob || !oracleVerifiedFirstSection()) return;
    startedJob = job.id;
    chrome.runtime.sendMessage({ command: "auto-start" }).catch(() => {});
  }

  observer.observe(document.documentElement, { childList: true, subtree: true, attributes: true,
    attributeFilter: ["class", "style", "hidden", "aria-hidden"] });
  checkForVerifiedApplication();
})();

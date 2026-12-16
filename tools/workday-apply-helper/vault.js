// Only the extension options page derives keys. The passphrase is never saved.
(() => {
  const get = id => document.getElementById(id);
  const form = get("login-settings");
  const status = text => { get("login-status").textContent = text; };
  const encoder = new TextEncoder();

  async function derive(salt) {
    const phrase = get("phrase").value;
    if (phrase.length < 12 || phrase === get("password").value) throw new Error();
    const material = await crypto.subtle.importKey("raw", encoder.encode(phrase), "PBKDF2", false, ["deriveKey"]);
    return crypto.subtle.deriveKey({ name: "PBKDF2", hash: "SHA-256", iterations: 600000, salt },
      material, { name: "AES-GCM", length: 256 }, false, ["encrypt", "decrypt"]);
  }

  async function perform(action) {
    for (const button of form.querySelectorAll("button")) button.disabled = true;
    try {
      await chrome.storage.session.remove("unlocked");
      if (action === "forget") {
        await chrome.storage.local.remove("vault");
        form.reset();
        return status("Sign-in removed.");
      }
      if (action === "lock") return status("Locked.");
      let details;
      if (action === "save") {
        const links = get("sites").value.trim().split(/\r?\n/).map(link => new URL(link.trim()));
        const sites = [...new Set(links.map(link => workdaySite(link.href)))];
        if (!sites.length || sites.includes(null)) return status("Use a complete HTTPS Workday job link on each line.");
        details = { sites, email: get("username").value.trim(), password: get("password").value };
        const salt = crypto.getRandomValues(new Uint8Array(16));
        const iv = crypto.getRandomValues(new Uint8Array(12));
        const key = await derive(salt);
        const data = await crypto.subtle.encrypt({ name: "AES-GCM", iv }, key, encoder.encode(JSON.stringify(details)));
        await chrome.storage.local.set({ vault: { salt: [...salt], iv: [...iv], data: [...new Uint8Array(data)] } });
      } else {
        const { vault } = await chrome.storage.local.get("vault");
        if (!vault) return status("Save a sign-in first.");
        const key = await derive(new Uint8Array(vault.salt));
        const data = await crypto.subtle.decrypt({ name: "AES-GCM", iv: new Uint8Array(vault.iv) },
          key, new Uint8Array(vault.data));
        details = JSON.parse(new TextDecoder().decode(data));
      }
      await chrome.storage.session.set({ unlocked: details });
      form.reset();
      status("Unlocked for this session on " + details.sites.join(", ") + ".");
    } catch {
      status("Locked. Check the job links and your separate unlock phrase.");
    } finally {
      get("password").value = get("phrase").value = "";
      for (const button of form.querySelectorAll("button")) button.disabled = false;
    }
  }

  form.onsubmit = event => { event.preventDefault(); perform("save"); };
  for (const id of ["lock", "unlock", "forget"]) get(id).onclick = () => perform(id);
  chrome.storage.session.get("unlocked").then(({ unlocked }) =>
    status(unlocked ? "Unlocked for " + unlocked.sites.join(", ") : "Sign-in locked or not configured."));
})();

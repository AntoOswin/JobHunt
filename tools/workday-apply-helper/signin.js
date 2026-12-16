// Workday may show Create Account before offering the existing-account form.
function workdaySignIn(run, active, status) {
  const { shown, available, normalize, unique, setText } = applicationFields;
  const manual = "Sign in manually or unlock an approved site in Settings.";
  const selector = id => '[data-automation-id="' + id + '"]';
  const problems = () => shown('input[autocomplete=one-time-code],[role=alert],[aria-invalid=true],iframe[src*="captcha" i]')
    .some(el => !el.matches("[role=alert]") || el.innerText.trim());
  const form = () => {
    const button = unique(shown("button" + selector("signInSubmitButton")));
    const root = button?.closest("form") || button?.closest('[role=dialog]') || document;
    const email = unique(shown("input" + selector("email"), root));
    const password = unique(shown('input[type=password]' + selector("password"), root));
    if (!button || normalize(button.innerText) !== "sign in" || !available(email) || !available(password) ||
        shown('input[type=password]').length !== 1 || shown(selector("createAccountSubmitButton")).length ||
        (button.form && new URL(button.formAction || button.form.action || location.href).origin !== location.origin)) return null;
    return { button, email, password };
  };
  return async () => {
    if (run.pending || run.attempted || document.hidden) return;
    if (problems()) {
      run.attempted = true;
      return status("Check the sign-in message or verification in Workday.");
    }
    const gate = unique(shown('button, a, [role=button]').filter(el => available(el) &&
      (normalize(el.innerText) === "sign in with email" ||
       (el.matches(selector("signInLink")) && normalize(el.innerText) === "sign in"))));
    const fields = form();
    if (!fields && (!gate || run.gates.has(gate))) return status(manual);
    run.pending = true;
    const address = location.href;
    try {
      const reply = await chrome.runtime.sendMessage({ command: fields ? "login" : "approved", job: run.key });
      if (!active() || location.href !== address || document.hidden || problems()) return;
      if (!reply) return status(manual);
      if (!fields) {
        if (available(gate)) {
          run.gates.add(gate);
          gate.click();
        }
        return;
      }
      if (form()?.button !== fields.button) return;
      const { email, password, button } = fields;
      run.attempted = true;
      if ((email.value && email.value !== reply.email) || (password.value && password.value !== reply.password)) {
        return status("Existing sign-in differs. Check it in Workday.");
      }
      if (!email.value) setText(email, reply.email);
      if (!password.value && form()?.password === password) setText(password, reply.password);
      await new Promise(resolve => setTimeout(resolve, 400));
      if (!active() || location.href !== address || document.hidden || problems() || form()?.button !== button ||
          !available(button) || email.value !== reply.email || password.value !== reply.password) return status(manual);
      status("Signing in once. Complete any verification in Workday.");
      button.click();
    } catch {
      if (active()) status(manual);
    } finally {
      run.pending = false;
    }
  };
}

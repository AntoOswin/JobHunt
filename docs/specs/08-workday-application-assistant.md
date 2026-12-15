# Workday application assistant

## Goal and user flow

Use one applicant profile across employers on Workday’s public job sites. The applicant opens a job, starts the helper from Chrome, and chooses how to begin. Workday can reuse a previous application, parse a résumé supplied by the applicant, or start a blank application. The helper handles common fields and lets the applicant review employer questions and the final submission.

## Behavior

- Match HTTPS job paths on myworkdayjobs.com and myworkdaysite.com, including locale and tenant prefixes. Bind the run to the current origin and posting path. Changing jobs ends the run.
- Keep settings in the local Chrome profile. Start on a toolbar click. With Auto mode enabled, also start when an application opens. Pause for sign-in, registration, verification and file selection.
- Fill only visible empty fields with recognized labels or Workday field identifiers. Preserve existing values. Skip ambiguous matches. Use only exact saved choices for application questions. Leave consent, signature and submission to the applicant.
- Allow optional automatic navigation on recognized profile steps. Wait for the page to settle, stop for incomplete required fields and validation errors, and avoid duplicate navigation. Keep the applicant in control on other steps.
- Provide a stop control, a link to settings and a short status message. A toolbar click on an existing application can restart assistance.

## Acceptance checks

Exercise multiple employer hosts, a hosted recruiting path, a lookalike domain, a changed job, missing method, sign-in, delayed controls, prefilled and required fields, custom questions and review. Verify that the helper can complete the profile flow without pressing Submit. Check live public entry points using a blank profile. Test applicant data and navigation in disposable fixtures.

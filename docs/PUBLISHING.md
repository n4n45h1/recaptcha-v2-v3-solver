# Publication and outreach plan

The goal is not maximum exposure on day one. It is to make the repository credible enough
that technical visitors can reproduce the demo, then convert early users into issue
reports and contributions.

## Before publishing

1. Choose the public repository name and keep it consistent in the README, package docs
   and release notes.
2. Set the GitHub description to the first README sentence:
   "Browserless reCAPTCHA v2/v3 token solver with a local 2Captcha-compatible API."
3. Add topics: `recaptcha`, `captcha`, `python`, `fastapi`, `curl-cffi`, `security-testing`,
   `automation`, `rust`, `bot-detection`.
4. Publish a `v0.1.0` release only after CI passes. Include the measured benchmark table
   and explicitly mark the Rust engine as experimental.
5. Pin one issue: "Verified targets and environment reports" with a template asking for
   reCAPTCHA mode, URL class, proxy country, solver version, result and redacted logs.
6. Add issue templates for `protocol regression`, `target verification`, and
   `benchmark report` before inviting external users.

## Launch artifacts

- README hero proof: the redacted token plus verifier response, already present.
- Technical diagram: `docs/assets/architecture.svg`.
- Benchmark chart: `docs/assets/benchmarks.svg`.
- A short release note titled "Browserless reCAPTCHA tokens with reproducible local API".
- A technical post explaining the v3 protobuf chain and why score claims are not
  guaranteed. Use measured numbers only.

## Outreach sequence

1. **Soft launch first**: share with a small group of Python/security-testing developers
   and ask for reproduction reports. Fix setup friction before broad promotion.
2. **GitHub ecosystem**: respond to relevant issues only where this project directly
   answers a question. Do not mass-comment on CAPTCHA threads.
3. **Developer communities**: post one technical write-up, not a feature advertisement.
   Suitable angles are "what the v3 reload protobuf actually contains" and "running a
   local 2Captcha-compatible API without outsourcing CAPTCHA solving".
4. **Rust community follow-up** only after `window-vm` has a verified end-to-end path.
   Do not promote it as the production engine before that.
5. **Documentation backlinks**: link the repository from benchmark reports, examples and
   discussions you control; never use fake stars, vote rings or copied benchmark claims.

## Metrics to track

- Time from first clone to first successful token.
- Percentage of readers who reach Quick Start versus Benchmarks.
- Number of external environment reports with reproducible details.
- CI pass rate and time to fix protocol regressions.
- Stars after technical posts, but treat stars as a lagging indicator rather than the goal.

## 30-day roadmap

| Week | Milestone |
|---|---|
| 1 | Public repo, CI green, v0.1.0 release, issue templates, first reproduction reports |
| 2 | v2 measured benchmark batch, better failure taxonomy, target verification matrix |
| 3 | Docker image or one-command dev container if users report setup friction |
| 4 | Technical follow-up post and roadmap decision for `window-vm` |

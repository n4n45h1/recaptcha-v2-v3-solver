# Security and responsible use

This repository is for authorized integration testing, research, and defensive
automation. Use it only on applications you own, operate, or are explicitly allowed to
test, or on public demo environments intended for testing.

Do not use it to access accounts, protected resources, or third-party sites without
permission. A minted token does not prove authorization, and Google or the target site
can still reject the request based on score, IP reputation, action, or policy.

## Handling secrets

- Keep API keys, passwords and proxy credentials in environment variables or `.env`.
- Do not commit `.env`, captured tokens, audio payloads, or reload/userverify dumps.
- Rotate any credential that was pasted into logs, issue reports, or a commit.
- `RC_API_KEY` protects only this local API; use a private network or stronger
  authentication before exposing the service.

## Reporting

Report vulnerabilities privately through the repository maintainer's preferred contact
or issue template. Include the affected component and reproduction steps, but do not
include credentials or unexpired tokens.

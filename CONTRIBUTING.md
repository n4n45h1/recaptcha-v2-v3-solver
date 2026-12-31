# Contributing

Contributions are welcome, especially protocol updates, target reports, tests, docs, and
benchmarks that can be reproduced.

## Before you submit

1. Run the offline API tests:

   ```bash
   python -m unittest discover -s tests -v
   ```

2. Run the solver self-test:

   ```bash
   python solve_service.py --selftest
   ```

3. If you touch `window-vm/`, also run:

   ```bash
   cd window-vm && cargo check
   ```

4. Keep secrets out of the tree. Never commit `.env`, proxy credentials, API keys, token
   captures, MP3 payloads, or generated reload dumps.

5. Keep the stdout contract stable: a successful CLI prints only the token as the final
   stdout line; diagnostics go to stderr.

6. Mark incomplete functionality as `Experimental` or `Planned` in code comments and
   documentation.

## Useful areas

- Current reCAPTCHA endpoint or payload changes
- Additional authorized demo targets and regression fixtures
- Safer task-type adapters for other CAPTCHA-service clients
- Reproducible benchmarks on other CPU/network environments
- The experimental Rust/Boa engine in `window-vm/`

Please open an issue with the target page type, reCAPTCHA mode, error output, and whether
a proxy was used. Do not post tokens, credentials, or private site keys.

# Repository improvement report

Date: 30 December 2026

## Before / after

| Area | Before | After |
|---|---|---|
| First impression | Explained the solver and API, but did not prove the result immediately | README opens with the value proposition, a redacted live token and backend verifier response |
| Capability truth | Features were listed without separating verified and experimental scope | Support matrix separates Implemented and Experimental; the Rust engine is explicitly not the production API path |
| Onboarding | CLI/API examples existed, but setup limits and score caveats were scattered | One-minute Quick Start, API examples, limitations and docs links are consolidated |
| Benchmarks | No executable benchmark harness or measured table | `benchmarks/benchmark.py`, raw JSON outputs, benchmark docs and generated SVG chart |
| Visuals | None | Architecture SVG, terminal demo transcript and measured timing SVG |
| Operations | No CI, license, security policy or issue templates | CI workflow, MIT license, security policy, contributing guide and issue templates |
| Repository hygiene | A stale 23 MB Windows binary was tracked | `window-vm.exe` removed; source-built binary paths remain ignored |
| Rust build | `window-vm` did not compile because `src/reload_template.txt` was missing | Missing template restored from the redacted Python constant; `cargo check` and 9 Rust tests pass |
| Publication plan | None | Concrete launch/outreach roadmap in `docs/PUBLISHING.md` |

## Measured results

Environment: Linux, Python 3.10.12, 8 CPUs. Live rows used public reCAPTCHA demo pages
through `http://127.0.0.1:18084`.

| Measurement | Result |
|---|---:|
| API `/health` ready | 0.362 s |
| API peak RSS during startup | 44.4 MB |
| v2 official demo token | 1/1, 10.332 s, 37.9 MB peak RSS |
| v3 Appspot demo tokens | 3/3, median 5.971 s, 35.5 MB peak RSS |
| Live v3 API, 2 concurrent tasks / 2 workers | 2/2, median 4.896 s, total 5.106 s |
| Mock API/queue overhead, 8 tasks / 4 workers | 8/8, median 0.210 s, total 0.224 s |
| Appspot v3 backend verification | `success: true`, `score: 0.9` |

Raw measurements are in `results/*.json`; interpretation and reproduction commands are in
[docs/BENCHMARKS.md](BENCHMARKS.md). These are snapshots, not general success-rate claims.

## Validation performed

- `python -m unittest discover -s tests -v` — 5/5 passed
- `python solve_service.py --selftest` — 69/70 checks passed; the only non-pass is the
  informational optional `faster-whisper` absence
- `(cd window-vm && cargo check)` — passed
- `(cd window-vm && cargo test)` — 9/9 passed
- API `/health` and `/openapi.json` smoke check — passed
- Markdown local-link check — passed
- GitHub YAML parse check — passed
- Live v3 CLI example without a proxy — token minted successfully in this environment

## Unverified or incomplete

- v2 measured batch is one run, not a statistically useful batch.
- Chromium/Playwright comparison was not measured.
- General success rate is not measured and must not be inferred from these snapshots.
- Image-classifier path remains experimental.
- `window-vm/` compiles and passes unit tests but is not verified as an end-to-end token
  engine and remains experimental.

## Changed files

### Modified

- `.gitignore`
- `README.md`
- `solve_service.py`

### Added — API and solver support

- `.env.example`
- `api_server.py`
- `audio_stt.py`
- `requirements.txt`
- `solver_api/__init__.py`
- `solver_api/app.py`
- `solver_api/models.py`
- `solver_api/solver.py`
- `solver_api/tasks.py`

### Added — tests and benchmarks

- `tests/fake_solver.py`
- `tests/test_api.py`
- `benchmarks/benchmark.py`
- `results/startup.json` / `.md`
- `results/v2-cli.json` / `.md`
- `results/v3-cli.json` / `.md`
- `results/v3-api-live.json` / `.md`
- `results/api-mock-concurrency.json` / `.md`

### Added — docs and visual assets

- `docs/API.md`
- `docs/ARCHITECTURE.md`
- `docs/BENCHMARKS.md`
- `docs/COMPARISON.md`
- `docs/PUBLISHING.md`
- `docs/demo.md`
- `docs/assets/architecture.svg`
- `docs/assets/benchmarks.svg`
- `CONTRIBUTING.md`
- `SECURITY.md`
- `LICENSE`

### Added — project operations

- `.github/workflows/ci.yml`
- `.github/ISSUE_TEMPLATE/protocol-regression.yml`
- `.github/ISSUE_TEMPLATE/target-verification.yml`
- `scripts/capture_demo.py`
- `scripts/render_benchmarks.py`
- `window-vm/src/reload_template.txt`

### Removed

- `window-vm.exe` — stale compiled artifact; the runtime looks for binaries under
  `window-vm/target/{release,debug}/`, not this root-level file.

## Publication strategy

The concrete plan is in [docs/PUBLISHING.md](PUBLISHING.md). The short version: publish
only with reproducible proof, soft-launch for environment reports, use technical write-ups
rather than broad CAPTCHA-bypass marketing, and promote the Rust engine only after an
end-to-end verification exists.

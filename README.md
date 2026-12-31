# reCAPTCHA Request Solver

Solve reCAPTCHA v2/v3 tokens over raw HTTPS — **no Chrome, Selenium, WebDriver, or hosted CAPTCHA account required**.

The production engine is a Python request-chain solver using `curl_cffi`. A separate Rust/Boa VM engine is included as an experimental research path, not as the API runtime.

> **Authorized testing only.** Use this on applications you own, operate, or are explicitly permitted to test, or on public demo environments intended for testing. See [SECURITY.md](SECURITY.md).

## Real demo

A live token was minted from the public Appspot v3 demo and submitted to its verifier:

```console
$ python solve_service.py --version v3 \
    --url https://recaptcha-demo.appspot.com/recaptcha-v3-request-scores.php \
    --sitekey 6LdKlZEpAAAAAAOQjzC2v_d36tWxCl6dWsozdSy9 \
    --action examples/v3scores --proxy http://127.0.0.1:18084
0cAIVhkDHhN5y7B_d4…xj4uw4Rl
```

```json
{"success": true, "score": 0.9, "action": "examples/v3scores"}
```

The token is redacted; tokens are normally single-use and expire in about 120 seconds. Full transcript: [docs/demo.md](docs/demo.md).

## Why this is different

- **Request-only protocol implementation** — v3 uses a minimal anchor → protobuf reload chain; v2 can use the audio challenge chain.
- **Browserless, not browser-hidden** — no browser process is launched; each solve uses direct HTTP, cookies and a Chrome-like TLS/client profile.
- **API compatible** — run it locally behind a 2Captcha v2-style `createTask` / `getTaskResult` interface or a native REST API.
- **Observable** — OpenAPI, health, stats, task TTL, callbacks, worker limits and reproducible benchmarks are included.
- **Honest capability split** — implemented, verified and experimental paths are separated instead of being merged into one marketing claim.

## Features

| Capability | Status | Notes |
|---|---|---|
| reCAPTCHA v2 normal | Implemented | Audio challenge path; verified on Google's public demo |
| reCAPTCHA v2 invisible | Implemented | `size=invisible`; verified on Appspot demo |
| reCAPTCHA v2 compact | Implemented | Uses `size=compact`; not separately benchmarked |
| reCAPTCHA v2 Enterprise | Implemented | Enterprise audio chain; public demo token verified |
| reCAPTCHA v3 | Implemented | Protobuf anchor/reload; verified score 0.9 on Appspot demo |
| reCAPTCHA v3 Enterprise | Implemented | Enterprise score chain; public demo token verified |
| Proxy support | Implemented | CLI and per-task proxy fields |
| Captured fingerprint replay | Implemented | For authorized score/reload comparison tests |
| Image challenge classifier | Experimental | Optional assets exist; not the primary path |
| Rust/Boa VM engine | Experimental | `window-vm/`; not required by the API |

## Quick start

Requires Python 3.10+.

```bash
python -m pip install -r requirements.txt
```

For fully local speech recognition, install `faster-whisper`; otherwise the audio path uses the Google STT fallback.

```bash
python -m pip install faster-whisper
```

Mint a v3 token:

```bash
python solve_service.py --version v3 \
  --url https://recaptcha-demo.appspot.com/recaptcha-v3-request-scores.php \
  --sitekey 6LdKlZEpAAAAAAOQjzC2v_d36tWxCl6dWsozdSy9 \
  --action examples/v3scores
```

Mint a v2 token through the audio path:

```bash
python solve_service.py --version v2 \
  --url https://www.google.com/recaptcha/api2/demo \
  --sitekey 6Le-wvkSAAAAAPBMRTvw0Q4Muexq9bi0DJwx_mJ- \
  --window off
```

On success, stdout contains only the `g-recaptcha-response` token. Diagnostics go to stderr.

## HTTP API

Start the local API:

```bash
python api_server.py --host 127.0.0.1 --port 8080 --workers 2
```

OpenAPI docs: `http://127.0.0.1:8080/docs`

### 2Captcha v2-compatible

```bash
curl -X POST http://127.0.0.1:8080/createTask \
  -H 'Content-Type: application/json' \
  -d '{
    "clientKey": "local",
    "task": {
      "type": "RecaptchaV3Task",
      "websiteURL": "https://recaptcha-demo.appspot.com/recaptcha-v3-request-scores.php",
      "websiteKey": "6LdKlZEpAAAAAAOQjzC2v_d36tWxCl6dWsozdSy9",
      "pageAction": "examples/v3scores",
      "proxy": "http://127.0.0.1:18084"
    }
  }'
```

```bash
curl -X POST http://127.0.0.1:8080/getTaskResult \
  -H 'Content-Type: application/json' \
  -d '{"clientKey":"local","taskId":"TASK_ID"}'
```

### Native REST

```bash
curl -X POST http://127.0.0.1:8080/v1/solve \
  -H 'Content-Type: application/json' \
  -d '{
    "url": "https://recaptcha-demo.appspot.com/recaptcha-v3-request-scores.php",
    "sitekey": "6LdKlZEpAAAAAAOQjzC2v_d36tWxCl6dWsozdSy9",
    "version": "v3",
    "action": "examples/v3scores",
    "wait": true
  }'
```

Also included: `/health`, `/stats`, `/v1/tasks/{id}`, legacy `/in.php`, `/res.php`, task callbacks and optional `RC_API_KEY` authentication. See [docs/API.md](docs/API.md).

## Benchmarks

Measured on Linux, Python 3.10.12, 8 CPUs, 30 December 2026. Live rows hit public reCAPTCHA demos through a local proxy.

![Measured benchmark chart](docs/assets/benchmarks.svg)

| Measurement | Result |
|---|---:|
| API `/health` ready | 0.362 s |
| v2 CLI token time, 1 run | 10.332 s |
| v3 CLI median token time, 3 runs | 5.971 s |
| v3 CLI peak RSS | 35.5 MB |
| Live v3 API median task time, 2 workers | 4.896 s |
| Mock API task median, 4 workers | 0.210 s |

These are measured snapshots, not a general success-rate claim. The full method, raw JSON and unmeasured items are in [docs/BENCHMARKS.md](docs/BENCHMARKS.md). Reproduce them with:

```bash
python benchmarks/benchmark.py --mode cli --version v3 --runs 3 --out results/v3-cli.json
```

## Architecture

![Architecture](docs/assets/architecture.svg)

- `solve_service.py` implements the direct reCAPTCHA request chains.
- `solver_api/` converts native and 2Captcha-compatible requests into one task model.
- Worker processes isolate cookies, proxy sessions and solver crashes.
- `window-vm/` is an experimental Rust/Boa VM sandbox and is not the production API path.

More detail: [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) · [docs/COMPARISON.md](docs/COMPARISON.md) · [docs/PUBLISHING.md](docs/PUBLISHING.md) · [docs/IMPROVEMENT_REPORT.md](docs/IMPROVEMENT_REPORT.md).

## Limitations

- Google scores and acceptance depend on IP reputation, target configuration, action matching and rate limits.
- A token is usually single-use and short-lived.
- `minScore` is only a requested value; the real score is known only after target-side verification.
- The v2 image path is experimental; the verified request-only path uses audio.
- The Rust/Boa engine is not a drop-in replacement yet.
- The API is designed for local/private deployment. Put real authentication and network controls in front of it before exposing it.

## Repository layout

```text
solve_service.py       browserless reCAPTCHA CLI and protocol engine
audio_stt.py           MP3 conversion and speech transcription fallback
api_server.py          API launcher
solver_api/            FastAPI task, queue and compatibility layer
benchmarks/            executable benchmark harness
scripts/               demo capture and chart generation
docs/                  API, architecture, demo and benchmark details
tests/                 offline API contract tests with a fake solver
window-vm/             experimental Rust/Boa VM engine
```

## Development

```bash
python -m unittest discover -s tests -v
python solve_service.py --selftest
(cd window-vm && cargo test)
```

The Python API tests use a fake solver command and do not call Google. The Rust tests cover the experimental engine only. Contribution rules are in [CONTRIBUTING.md](CONTRIBUTING.md).

## License

[MIT](LICENSE)

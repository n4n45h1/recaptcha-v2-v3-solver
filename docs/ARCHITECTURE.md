# Architecture

![Architecture](assets/architecture.svg)

The production path is deliberately small:

1. A client calls the CLI or HTTP API.
2. The API normalizes native and 2Captcha-style task payloads into one `SolveSpec`.
3. A worker starts `solve_service.py` as an isolated subprocess.
4. The solver talks directly to Google's reCAPTCHA endpoints through `curl_cffi`.
5. A token is returned on stdout; diagnostics stay on stderr.

## Request engine

`solve_service.py` implements two protocol families.

### v3 and score-based Enterprise

- Resolve the current render version from `api.js` or `enterprise.js`.
- Build the origin `co` parameter and request `/api2/anchor` or `/enterprise/anchor`.
- Extract `recaptcha-token` from the anchor response.
- Build the score-based `/reload` protobuf body (`v`, `c`, `reason`, `action`, `k`).
- Parse the guarded `rresp` response and return the token.

No browser, JavaScript runtime, image challenge, or audio challenge is needed for this
path.

### v2 and v2 Enterprise

- Fetch `anchor` with `size=normal`, `invisible`, or `compact`.
- Submit `reload` and parse the challenge descriptor.
- Fetch `/payload` when an audio fallback is available.
- Convert MP3 to WAV/FLAC and transcribe it with faster-whisper or Google STT.
- Submit `/userverify` and return `uvresp`.

Enterprise uses the same chain with `/recaptcha/enterprise/*` endpoints.

## API layer

`solver_api/` is a FastAPI wrapper around the stable CLI contract. This keeps the solver
engine independent from the HTTP layer and makes failures observable as subprocess exit
codes and stderr diagnostics.

- `solver_api/models.py` defines native and compatibility payloads.
- `solver_api/solver.py` maps task types and launches solver subprocesses.
- `solver_api/tasks.py` owns queueing, workers, TTL, callbacks and stats.
- `solver_api/app.py` exposes the endpoints.

Concurrency is bounded by `RC_WORKERS`; each live solve is a separate process, cookie jar
and network session.

## Experimental Rust engine

`window-vm/` is a separate Rust/Boa research engine. It contains a fake browser window,
probe surface and VM-sandbox work intended to execute captured reCAPTCHA JavaScript more
faithfully. It is not the production API path and is not required for `api_server.py`.

Treat it as **Experimental**. The crate passes `cargo check` in this tree, but unfinished
VM integration and missing end-to-end verification mean it is not a production solver.
Build or VM status does not change the production Python solver/API contract.

## Trust boundaries

- API secrets are optional and environment-only (`RC_API_KEY`).
- Proxies are passed per task or per process and are never persisted by the API layer.
- Token values are returned to the caller and are not logged by the HTTP API.
- The solver cannot guarantee Google score, IP reputation, or target-side acceptance.

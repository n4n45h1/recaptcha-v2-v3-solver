# API reference

The service exposes a native REST API and a 2Captcha v2-compatible API. The compatibility
API is a wire-format adapter; it does not call 2Captcha or any hosted CAPTCHA service.

## Base URLs

```text
http://127.0.0.1:8080          default local server
/docs                          interactive OpenAPI documentation
/openapi.json                  machine-readable schema
```

Set `RC_API_KEY` before starting the server to require authentication. Compatibility
requests send it as `clientKey`; native requests may send `X-API-Key` or `clientKey`.

## Endpoints

| Endpoint | Purpose | Compatibility |
|---|---|---|
| `POST /v1/solve` | Submit a native task; synchronous by default | Native |
| `GET /v1/tasks/{task_id}` | Read a native task | Native |
| `POST /createTask` | Create an asynchronous task | 2Captcha v2 |
| `POST /getTaskResult` | Poll an asynchronous task | 2Captcha v2 |
| `GET`/`POST /in.php` | Legacy submit endpoint | 2Captcha legacy |
| `GET`/`POST /res.php` | Legacy result endpoint | 2Captcha legacy |
| `GET /health` | Liveness and worker state | Operational |
| `GET /stats` | Queue, completion and latency statistics | Operational |

## Native solve

`POST /v1/solve` returns a completed task by default. Set `"wait": false` to receive a
task ID immediately and poll `/v1/tasks/{id}`.

```json
{
  "url": "https://recaptcha-demo.appspot.com/recaptcha-v3-request-scores.php",
  "sitekey": "6LdKlZEpAAAAAAOQjzC2v_d36tWxCl6dWsozdSy9",
  "version": "v3",
  "enterprise": false,
  "action": "examples/v3scores",
  "proxy": "http://127.0.0.1:18084",
  "timeoutSeconds": 120,
  "wait": true
}
```

Useful fields:

| Field | Meaning |
|---|---|
| `version` | `v2` or `v3` |
| `enterprise` | Use `/recaptcha/enterprise/*` endpoints |
| `invisible` | Set v2 `size=invisible` |
| `action` | v3 action expected by the target backend |
| `anchor` | Captured `/api2/anchor` or `/enterprise/anchor` URL |
| `fingerprint` | JSON file with captured reload fields |
| `proxy` | Full `http://` or `socks5://` URL for the solver session |
| `callbackUrl` | Optional HTTP POST target when the task finishes |
| `timeoutSeconds` | Maximum solver run time |

## 2Captcha-compatible flow

### `POST /createTask`

```json
{
  "clientKey": "local",
  "task": {
    "type": "RecaptchaV3Task",
    "websiteURL": "https://recaptcha-demo.appspot.com/recaptcha-v3-request-scores.php",
    "websiteKey": "6LdKlZEpAAAAAAOQjzC2v_d36tWxCl6dWsozdSy9",
    "pageAction": "examples/v3scores",
    "proxy": "http://127.0.0.1:18084"
  }
}
```

Supported task type names are derived from the common 2Captcha convention:

- `RecaptchaV2TaskProxyless`, `RecaptchaV2Task`
- `RecaptchaV2EnterpriseTaskProxyless`, `RecaptchaV2EnterpriseTask`
- `RecaptchaV3TaskProxyless`, `RecaptchaV3Task`
- `RecaptchaV3EnterpriseTaskProxyless`, `RecaptchaV3EnterpriseTask`
- `RecaptchaEnterpriseTaskProxyless` is treated as v3 Enterprise

Structured proxy fields are also accepted: `proxyType`, `proxyAddress`, `proxyPort`,
`proxyLogin`, and `proxyPassword`.

### `POST /getTaskResult`

```json
{"clientKey": "local", "taskId": "TASK_ID"}
```

A ready result has the standard shape:

```json
{
  "errorId": 0,
  "status": "ready",
  "solution": {
    "gRecaptchaResponse": "TOKEN",
    "token": "TOKEN",
    "version": "v3",
    "enterprise": false,
    "action": "examples/v3scores",
    "requestedMinScore": null,
    "score": null
  }
}
```

`minScore` is copied to `requestedMinScore`. It does not guarantee Google's score; the
`score` field remains `null` unless a caller verifies the token against its own backend.

## Errors

Compatibility errors use `errorId`, `errorCode`, and `errorDescription`. Native errors
return an HTTP status and JSON detail. Common solver errors include:

- `ERROR_CAPTCHA_UNSOLVABLE`
- `ERROR_SOLVER_TIMEOUT`
- `ERROR_SOLVER_NOT_FOUND`
- `ERROR_KEY_DOES_NOT_EXIST`

Task records expire after `RC_TASK_TTL` seconds.

## Configuration

| Variable | Default | Purpose |
|---|---:|---|
| `RC_API_HOST` | `127.0.0.1` | API bind host |
| `RC_API_PORT` | `8080` | API bind port |
| `RC_API_KEY` | unset | Shared API key; unset means open local service |
| `RC_WORKERS` | `2` | Concurrent solver subprocesses |
| `RC_TASK_TTL` | `3600` | Finished-task retention |
| `RC_SOLVER_PATH` | `solve_service.py` | Solver executable path |
| `RC_SOLVER_COMMAND` | unset | Alternate solver command for tests/adapters |
| `RC_PROXY` | unset | Default CLI proxy |

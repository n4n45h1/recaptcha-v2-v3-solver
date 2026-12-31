# Terminal demo

Recorded on this repository's Linux test environment on 30 December 2026.
The token is intentionally redacted; tokens are single-use and expire quickly.

```console
$ python solve_service.py --version v3 \
    --url https://recaptcha-demo.appspot.com/recaptcha-v3-request-scores.php \
    --sitekey 6LdKlZEpAAAAAAOQjzC2v_d36tWxCl6dWsozdSy9 \
    --action examples/v3scores --proxy http://127.0.0.1:18084
0cAIVhkDHhN5y7B_d4…xj4uw4Rl

# minted in 6.947s; token length 2190 bytes
```

The same token was submitted to the public Appspot verifier:

```json
{
  "success": true,
  "score": 0.9,
  "action": "examples/v3scores"
}
```

This verifies the token against the demo backend. It does not claim a reusable
success rate or a guaranteed score on third-party sites.

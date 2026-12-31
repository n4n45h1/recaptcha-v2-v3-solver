# Benchmark results

```json
{
  "mode": "api",
  "startup_s": 0.368,
  "total_s": 0.224,
  "workers": 4,
  "concurrency": 8,
  "server_peak_rss_mb": 45.0,
  "runs": [
    {
      "ok": true,
      "elapsed_s": 0.21,
      "token_len": 409,
      "error": null,
      "run": 1,
      "cpu_s": null,
      "peak_rss_mb": null
    },
    {
      "ok": true,
      "elapsed_s": 0.212,
      "token_len": 409,
      "error": null,
      "run": 2,
      "cpu_s": null,
      "peak_rss_mb": null
    },
    {
      "ok": true,
      "elapsed_s": 0.21,
      "token_len": 409,
      "error": null,
      "run": 3,
      "cpu_s": null,
      "peak_rss_mb": null
    },
    {
      "ok": true,
      "elapsed_s": 0.21,
      "token_len": 409,
      "error": null,
      "run": 4,
      "cpu_s": null,
      "peak_rss_mb": null
    },
    {
      "ok": true,
      "elapsed_s": 0.211,
      "token_len": 409,
      "error": null,
      "run": 5,
      "cpu_s": null,
      "peak_rss_mb": null
    },
    {
      "ok": true,
      "elapsed_s": 0.211,
      "token_len": 409,
      "error": null,
      "run": 6,
      "cpu_s": null,
      "peak_rss_mb": null
    },
    {
      "ok": true,
      "elapsed_s": 0.208,
      "token_len": 409,
      "error": null,
      "run": 7,
      "cpu_s": null,
      "peak_rss_mb": null
    },
    {
      "ok": true,
      "elapsed_s": 0.208,
      "token_len": 409,
      "error": null,
      "run": 8,
      "cpu_s": null,
      "peak_rss_mb": null
    }
  ],
  "summary": {
    "runs": 8,
    "success": 8,
    "failure": 0,
    "success_rate": 1.0,
    "median_s": 0.21,
    "mean_s": 0.21,
    "min_s": 0.208,
    "max_s": 0.212,
    "mean_cpu_s": null,
    "peak_rss_mb": null,
    "errors": {}
  },
  "environment": {
    "python": "3.10.12",
    "platform": "linux",
    "cpu_count": 8,
    "generated_at": 1798623603
  }
}
```

| Metric | Value |
|---|---:|
| Runs | 8 |
| Success | 8 |
| Failure | 0 |
| Median seconds | 0.21 |
| Mean seconds | 0.21 |
| Peak RSS MB | None |

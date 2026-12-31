# Benchmark results

```json
{
  "mode": "cli",
  "runs": [
    {
      "run": 1,
      "ok": true,
      "elapsed_s": 7.235,
      "cpu_s": 0.192,
      "peak_rss_mb": 35.5,
      "exit": 0,
      "token_len": 2233,
      "error": null
    },
    {
      "run": 2,
      "ok": true,
      "elapsed_s": 5.428,
      "cpu_s": 0.165,
      "peak_rss_mb": 35.5,
      "exit": 0,
      "token_len": 2233,
      "error": null
    },
    {
      "run": 3,
      "ok": true,
      "elapsed_s": 5.971,
      "cpu_s": 0.147,
      "peak_rss_mb": 35.5,
      "exit": 0,
      "token_len": 2233,
      "error": null
    }
  ],
  "summary": {
    "runs": 3,
    "success": 3,
    "failure": 0,
    "success_rate": 1.0,
    "median_s": 5.971,
    "mean_s": 6.211,
    "min_s": 5.428,
    "max_s": 7.235,
    "mean_cpu_s": 0.168,
    "peak_rss_mb": 35.5,
    "errors": {}
  },
  "environment": {
    "python": "3.10.12",
    "platform": "linux",
    "cpu_count": 8,
    "generated_at": 1798623557
  }
}
```

| Metric | Value |
|---|---:|
| Runs | 3 |
| Success | 3 |
| Failure | 0 |
| Median seconds | 5.971 |
| Mean seconds | 6.211 |
| Peak RSS MB | 35.5 |

# Benchmark results

```json
{
  "mode": "api",
  "startup_s": 0.363,
  "total_s": 5.106,
  "workers": 2,
  "concurrency": 2,
  "server_peak_rss_mb": 44.9,
  "runs": [
    {
      "ok": true,
      "elapsed_s": 5.101,
      "token_len": 2190,
      "error": null,
      "run": 1,
      "cpu_s": null,
      "peak_rss_mb": null
    },
    {
      "ok": true,
      "elapsed_s": 4.692,
      "token_len": 2190,
      "error": null,
      "run": 2,
      "cpu_s": null,
      "peak_rss_mb": null
    }
  ],
  "summary": {
    "runs": 2,
    "success": 2,
    "failure": 0,
    "success_rate": 1.0,
    "median_s": 4.896,
    "mean_s": 4.896,
    "min_s": 4.692,
    "max_s": 5.101,
    "mean_cpu_s": null,
    "peak_rss_mb": null,
    "errors": {}
  },
  "environment": {
    "python": "3.10.12",
    "platform": "linux",
    "cpu_count": 8,
    "generated_at": 1798623589
  }
}
```

| Metric | Value |
|---|---:|
| Runs | 2 |
| Success | 2 |
| Failure | 0 |
| Median seconds | 4.896 |
| Mean seconds | 4.896 |
| Peak RSS MB | None |

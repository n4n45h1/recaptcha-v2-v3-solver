#!/usr/bin/env python3
"""Launch the request-based reCAPTCHA solver API."""

import argparse
import os


def main() -> int:
    parser = argparse.ArgumentParser(description="reCAPTCHA solver API server")
    parser.add_argument("--host", default=os.environ.get("RC_API_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("RC_API_PORT", "8080")))
    parser.add_argument("--workers", type=int, default=int(os.environ.get("RC_WORKERS", "2")))
    parser.add_argument("--reload", action="store_true")
    args = parser.parse_args()
    os.environ["RC_WORKERS"] = str(args.workers)
    import uvicorn
    uvicorn.run("solver_api.app:app", host=args.host, port=args.port,
                reload=args.reload, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

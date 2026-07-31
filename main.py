"""Convenience entry point for the Redis/STM readiness check."""

from scripts.check_redis_cloud import main

if __name__ == "__main__":
    raise SystemExit(main())

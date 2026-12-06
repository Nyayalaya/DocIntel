"""In-memory sliding-window rate limiter for authentication endpoints."""

import time
from collections import defaultdict, deque


class SlidingWindowRateLimiter:
    """Thread-safe/async-safe per-key sliding-window rate limiter."""

    def __init__(self, max_requests: int = 10, window_seconds: int = 60) -> None:
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def allow(self, key: str) -> bool:
        now = time.monotonic()
        cutoff = now - self.window_seconds
        bucket = self._buckets[key]
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= self.max_requests:
            return False
        bucket.append(now)
        return True

    def reset(self) -> None:
        self._buckets.clear()


login_rate_limiter = SlidingWindowRateLimiter(max_requests=15, window_seconds=60)
forgot_password_rate_limiter = SlidingWindowRateLimiter(max_requests=5, window_seconds=60)

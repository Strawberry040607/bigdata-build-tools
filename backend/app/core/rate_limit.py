"""
In-memory Rate Limiter
防止暴力破解登录等敏感端点
"""
import time
import logging
from collections import defaultdict
from fastapi import HTTPException, status

logger = logging.getLogger(__name__)


class RateLimiter:
    """Simple sliding-window rate limiter (in-memory, single-process).

    Usage::

        limiter = RateLimiter(max_attempts=5, window_seconds=60)

        @router.post("/login")
        async def login(request: Request):
            limiter.check(request.client.host)
            ...
    """

    def __init__(self, max_attempts: int = 5, window_seconds: int = 60):
        self.max_attempts = max_attempts
        self.window = window_seconds
        self._attempts: dict[str, list[float]] = defaultdict(list)

    def check(self, key: str) -> None:
        """Raise 429 if *key* has exceeded the rate limit."""
        now = time.time()
        # Evict expired entries
        self._attempts[key] = [
            t for t in self._attempts[key] if now - t < self.window
        ]

        if len(self._attempts[key]) >= self.max_attempts:
            logger.warning("Rate limit exceeded for %s", key)
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail=f"请求过于频繁，请 {self.window} 秒后重试",
            )

        self._attempts[key].append(now)


# ── Pre-built limiters ──

# 登录: 每分钟最多 5 次尝试 (per IP)
login_limiter = RateLimiter(max_attempts=5, window_seconds=60)

"""Rate limiting with sliding window algorithm."""
import time
import asyncio
from typing import Dict, Optional
from collections import deque


class RateLimiter:
    """Sliding window rate limiter."""

    def __init__(self, max_requests: int, window_seconds: int):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._requests: Dict[int, deque] = {}
        self._lock = asyncio.Lock()

    async def is_allowed(self, identifier: int) -> bool:
        """Check if request is allowed."""
        async with self._lock:
            now = time.time()
            requests = self._requests.get(identifier)

            if requests is None:
                self._requests[identifier] = deque([now])
                return True

            # Remove old requests outside the window
            while requests and requests[0] <= now - self.window_seconds:
                requests.popleft()

            if len(requests) >= self.max_requests:
                return False

            requests.append(now)
            return True

    async def get_remaining(self, identifier: int) -> int:
        """Get remaining requests."""
        async with self._lock:
            now = time.time()
            requests = self._requests.get(identifier)

            if requests is None:
                return self.max_requests

            # Remove old requests
            while requests and requests[0] <= now - self.window_seconds:
                requests.popleft()

            return max(0, self.max_requests - len(requests))

    async def reset(self, identifier: int) -> None:
        """Reset rate limit for identifier."""
        async with self._lock:
            self._requests.pop(identifier, None)

    async def cleanup(self) -> None:
        """Clean up old entries."""
        async with self._lock:
            now = time.time()
            to_remove = []
            for identifier, requests in self._requests.items():
                while requests and requests[0] <= now - self.window_seconds:
                    requests.popleft()
                if not requests:
                    to_remove.append(identifier)
            for identifier in to_remove:
                self._requests.pop(identifier, None)


class RateLimitManager:
    """Manage multiple rate limiters for different actions."""

    def __init__(self):
        # API calls: 100 requests per minute
        self.api_limiter = RateLimiter(max_requests=100, window_seconds=60)

        # Invite creation: 10 per hour
        self.invite_creation_limiter = RateLimiter(max_requests=10, window_seconds=3600)

        # Accept attempts: 30 per minute
        self.accept_limiter = RateLimiter(max_requests=30, window_seconds=60)

        # Database queries: 1000 per minute
        self.db_limiter = RateLimiter(max_requests=1000, window_seconds=60)

        # Admin actions: 20 per minute
        self.admin_limiter = RateLimiter(max_requests=20, window_seconds=60)

    async def check_api(self, uid: int) -> bool:
        """Check API rate limit."""
        return await self.api_limiter.is_allowed(uid)

    async def check_invite_creation(self, uid: int) -> bool:
        """Check invite creation rate limit."""
        return await self.invite_creation_limiter.is_allowed(uid)

    async def check_accept(self, uid: int) -> bool:
        """Check accept rate limit."""
        return await self.accept_limiter.is_allowed(uid)

    async def check_db(self, uid: int) -> bool:
        """Check database rate limit."""
        return await self.db_limiter.is_allowed(uid)

    async def check_admin(self, uid: int) -> bool:
        """Check admin action rate limit."""
        return await self.admin_limiter.is_allowed(uid)

    async def get_api_remaining(self, uid: int) -> int:
        """Get remaining API requests."""
        return await self.api_limiter.get_remaining(uid)

    async def get_invite_creation_remaining(self, uid: int) -> int:
        """Get remaining invite creations."""
        return await self.invite_creation_limiter.get_remaining(uid)

    async def cleanup(self) -> None:
        """Clean up all limiters."""
        await self.api_limiter.cleanup()
        await self.invite_creation_limiter.cleanup()
        await self.accept_limiter.cleanup()
        await self.db_limiter.cleanup()
        await self.admin_limiter.cleanup()


class RateLimitExceeded(Exception):
    """Rate limit exceeded exception."""

    def __init__(self, limiter_name: str, retry_after: int):
        self.limiter_name = limiter_name
        self.retry_after = retry_after
        super().__init__(f"Rate limit exceeded for {limiter_name}. Retry after {retry_after} seconds.")


async def check_rate_limit(limiter: RateLimiter, identifier: int, limiter_name: str) -> None:
    """Check rate limit and raise exception if exceeded."""
    if not await limiter.is_allowed(identifier):
        remaining = await limiter.get_remaining(identifier)
        if remaining == 0:
            raise RateLimitExceeded(limiter_name, limiter.window_seconds)

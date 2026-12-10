"""Monitoring and health checks."""
import time
import asyncio
import psutil
from typing import Dict, Any, Optional
from dataclasses import dataclass, asdict


@dataclass
class HealthStatus:
    """Health status dataclass."""
    status: str
    timestamp: float
    database: bool
    cache: bool
    bot: bool
    memory_usage: float
    cpu_usage: float
    uptime: float


class MetricsCollector:
    """Collect application metrics."""

    def __init__(self):
        self.start_time = time.time()
        self.request_count = 0
        self.error_count = 0
        self.slow_requests = 0
        self._lock = asyncio.Lock()

    async def increment_request(self) -> None:
        """Increment request counter."""
        async with self._lock:
            self.request_count += 1

    async def increment_error(self) -> None:
        """Increment error counter."""
        async with self._lock:
            self.error_count += 1

    async def increment_slow_request(self) -> None:
        """Increment slow request counter."""
        async with self._lock:
            self.slow_requests += 1

    async def get_metrics(self) -> Dict[str, Any]:
        """Get current metrics."""
        async with self._lock:
            return {
                "request_count": self.request_count,
                "error_count": self.error_count,
                "slow_requests": self.slow_requests,
                "error_rate": self.error_count / self.request_count if self.request_count > 0 else 0,
                "uptime_seconds": time.time() - self.start_time
            }

    async def reset_metrics(self) -> None:
        """Reset metrics."""
        async with self._lock:
            self.request_count = 0
            self.error_count = 0
            self.slow_requests = 0


class HealthChecker:
    """Health check manager."""

    def __init__(self, db, cache, bot):
        self.db = db
        self.cache = cache
        self.bot = bot
        self.metrics = MetricsCollector()

    async def check_database(self) -> bool:
        """Check database health."""
        try:
            result = await self.db.one("SELECT 1")
            return result is not None
        except Exception:
            return False

    async def check_cache(self) -> bool:
        """Check cache health."""
        try:
            # Try to get/set a test value
            await self.cache.admin_cache.set("health_check", "ok", ttl=10)
            result = await self.cache.admin_cache.get("health_check")
            await self.cache.admin_cache.delete("health_check")
            return result == "ok"
        except Exception:
            return False

    async def check_bot(self) -> bool:
        """Check bot health."""
        try:
            await self.bot.get_me()
            return True
        except Exception:
            return False

    def get_system_metrics(self) -> Dict[str, float]:
        """Get system metrics."""
        process = psutil.Process()
        return {
            "memory_usage_mb": process.memory_info().rss / 1024 / 1024,
            "cpu_usage_percent": process.cpu_percent(),
            "uptime_seconds": time.time() - process.create_time()
        }

    async def get_health_status(self) -> HealthStatus:
        """Get comprehensive health status."""
        db_healthy = await self.check_database()
        cache_healthy = await self.check_cache()
        bot_healthy = await self.check_bot()

        system_metrics = self.get_system_metrics()

        overall_status = "healthy"
        if not db_healthy or not bot_healthy:
            overall_status = "unhealthy"
        elif not cache_healthy:
            overall_status = "degraded"

        return HealthStatus(
            status=overall_status,
            timestamp=time.time(),
            database=db_healthy,
            cache=cache_healthy,
            bot=bot_healthy,
            memory_usage=system_metrics["memory_usage_mb"],
            cpu_usage=system_metrics["cpu_usage_percent"],
            uptime=system_metrics["uptime_seconds"]
        )

    async def health_check_response(self) -> Dict[str, Any]:
        """Get health check response for API."""
        health = await self.get_health_status()
        metrics = await self.metrics.get_metrics()

        return {
            "status": health.status,
            "timestamp": health.timestamp,
            "checks": {
                "database": health.database,
                "cache": health.cache,
                "bot": health.bot
            },
            "metrics": {
                "memory_usage_mb": round(health.memory_usage, 2),
                "cpu_usage_percent": round(health.cpu_usage, 2),
                "uptime_seconds": round(health.uptime, 2),
                "request_count": metrics["request_count"],
                "error_count": metrics["error_count"],
                "error_rate": round(metrics["error_rate"], 4)
            }
        }


class PerformanceMonitor:
    """Monitor performance of operations."""

    def __init__(self, metrics_collector: MetricsCollector):
        self.metrics = metrics_collector
        self.slow_threshold = 1.0  # seconds

    async def track_operation(self, operation_name: str, operation):
        """Track operation performance."""
        start_time = time.time()
        try:
            result = await operation
            duration = time.time() - start_time

            await self.metrics.increment_request()

            if duration > self.slow_threshold:
                await self.metrics.increment_slow_request()

            return result
        except Exception:
            await self.metrics.increment_error()
            raise

    def track_sync_operation(self, operation_name: str, operation):
        """Track synchronous operation performance."""
        start_time = time.time()
        try:
            result = operation()
            duration = time.time() - start_time

            if duration > self.slow_threshold:
                # Log slow operation
                pass

            return result
        except Exception:
            raise


async def setup_monitoring(db, cache, bot) -> HealthChecker:
    """Setup monitoring for the application."""
    return HealthChecker(db, cache, bot)

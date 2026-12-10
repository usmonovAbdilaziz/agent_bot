"""Simple in-memory cache with TTL support."""
import time
import asyncio
from typing import Any, Optional, Dict
from collections import OrderedDict


class TTLCache:
    """TTL qo'llab-quvvatlaydigan memory cache."""

    def __init__(self, max_size: int = 1000, default_ttl: int = 300):
        self.max_size = max_size
        self.default_ttl = default_ttl
        self._cache: Dict[str, tuple[Any, float, asyncio.TimerHandle]] = OrderedDict()
        self._lock = asyncio.Lock()

    async def get(self, key: str) -> Optional[Any]:
        """Cache'dan ma'lumot olish."""
        async with self._lock:
            entry = self._cache.get(key)
            if entry is None:
                return None
            value, expires_at, _ = entry
            if expires_at <= time.time():
                self._remove(key)
                return None
            self._cache.move_to_end(key)
            return value

    async def set(self, key: str, value: Any, ttl: Optional[int] = None) -> None:
        """Cache'da ma'lumot saqlash."""
        ttl = ttl if ttl is not None else self.default_ttl
        expires_at = time.time() + ttl

        async with self._lock:
            self._remove(key)
            while len(self._cache) >= self.max_size:
                self._remove(next(iter(self._cache)))

            timer = asyncio.get_event_loop().call_later(ttl, self._remove_sync, key)
            self._cache[key] = (value, expires_at, timer)

    async def delete(self, key: str) -> None:
        """Cache'dan ma'lumot o'chirish."""
        async with self._lock:
            self._remove(key)

    async def clear(self) -> None:
        """Barcha cache'ni tozalash."""
        async with self._lock:
            for key in list(self._cache.keys()):
                self._remove(key)

    def _remove(self, key: str) -> None:
        """Internal remove method (must be called with lock)."""
        entry = self._cache.pop(key, None)
        if entry:
            _, _, timer = entry
            timer.cancel()

    def _remove_sync(self, key: str) -> None:
        """Synchronous remove for timer callback."""
        self._cache.pop(key, None)

    async def size(self) -> int:
        """Cache o'lchamini qaytarish."""
        async with self._lock:
            return len(self._cache)


class CacheManager:
    """Global cache manager for different data types."""

    def __init__(self):
        self.user_cache = TTLCache(max_size=500, default_ttl=600)  # 10 minutes
        self.invite_cache = TTLCache(max_size=1000, default_ttl=300)  # 5 minutes
        self.admin_cache = TTLCache(max_size=100, default_ttl=3600)  # 1 hour
        self.profile_cache = TTLCache(max_size=500, default_ttl=1800)  # 30 minutes

    async def get_user(self, uid: int) -> Optional[Dict]:
        """Foydalanuvchi ma'lumotlarini cache'dan olish."""
        return await self.user_cache.get(f"user:{uid}")

    async def set_user(self, uid: int, data: Dict, ttl: int = 600) -> None:
        """Foydalanuvchi ma'lumotlarini cache'da saqlash."""
        await self.user_cache.set(f"user:{uid}", data, ttl)

    async def get_invite(self, invite_id: int) -> Optional[Dict]:
        """Taklif ma'lumotlarini cache'dan olish."""
        return await self.invite_cache.get(f"invite:{invite_id}")

    async def set_invite(self, invite_id: int, data: Dict, ttl: int = 300) -> None:
        """Taklif ma'lumotlarini cache'da saqlash."""
        await self.invite_cache.set(f"invite:{invite_id}", data, ttl)

    async def invalidate_invite(self, invite_id: int) -> None:
        """Taklif cache'ni invalidatsiya qilish."""
        await self.invite_cache.delete(f"invite:{invite_id}")

    async def get_admin(self) -> Optional[int]:
        """Admin ID'sini cache'dan olish."""
        return await self.admin_cache.get("admin")

    async def set_admin(self, admin_id: int, ttl: int = 3600) -> None:
        """Admin ID'sini cache'da saqlash."""
        await self.admin_cache.set("admin", admin_id, ttl)

    async def invalidate_admin(self) -> None:
        """Admin cache'ni invalidatsiya qilish."""
        await self.admin_cache.delete("admin")

    async def get_profile(self, uid: int) -> Optional[Dict]:
        """Profile ma'lumotlarini cache'dan olish."""
        return await self.profile_cache.get(f"profile:{uid}")

    async def set_profile(self, uid: int, data: Dict, ttl: int = 1800) -> None:
        """Profile ma'lumotlarini cache'da saqlash."""
        await self.profile_cache.set(f"profile:{uid}", data, ttl)

    async def invalidate_profile(self, uid: int) -> None:
        """Profile cache'ni invalidatsiya qilish."""
        await self.profile_cache.delete(f"profile:{uid}")

    async def clear_all(self) -> None:
        """Barcha cache'larni tozalash."""
        await self.user_cache.clear()
        await self.invite_cache.clear()
        await self.admin_cache.clear()
        await self.profile_cache.clear()

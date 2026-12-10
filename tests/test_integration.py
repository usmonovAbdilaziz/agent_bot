"""Integration tests for optimized components."""
import asyncio
import pytest
import pytest_asyncio
import time
from cache import TTLCache, CacheManager
from rate_limiter import RateLimiter, RateLimitManager, RateLimitExceeded
from validators import (
    InviteCreateRequest, AcceptRequest, UnlockGiftRequest,
    RequestValidator, ValidationError,
    sanitize_string, validate_phone_number, validate_user_id
)


class TestTTLCache:
    """Test TTL cache functionality."""

    @pytest_asyncio.fixture
    async def cache(self):
        return TTLCache(max_size=10, default_ttl=1)

    async def test_cache_set_get(self, cache):
        """Test basic set and get operations."""
        await cache.set("key1", "value1")
        result = await cache.get("key1")
        assert result == "value1"

    async def test_cache_ttl(self, cache):
        """Test TTL expiration."""
        await cache.set("key1", "value1", ttl=0.5)
        assert await cache.get("key1") == "value1"
        await asyncio.sleep(0.6)
        assert await cache.get("key1") is None

    async def test_cache_max_size(self, cache):
        """Test max size eviction."""
        for i in range(15):
            await cache.set(f"key{i}", f"value{i}")
        # Should only keep last 10
        assert await cache.size() <= 10

    async def test_cache_delete(self, cache):
        """Test delete operation."""
        await cache.set("key1", "value1")
        await cache.delete("key1")
        assert await cache.get("key1") is None

    async def test_cache_clear(self, cache):
        """Test clear operation."""
        await cache.set("key1", "value1")
        await cache.set("key2", "value2")
        await cache.clear()
        assert await cache.size() == 0


class TestCacheManager:
    """Test cache manager."""

    @pytest_asyncio.fixture
    async def manager(self):
        return CacheManager()

    async def test_user_cache(self, manager):
        """Test user caching."""
        await manager.set_user(1, {"name": "Test"})
        result = await manager.get_user(1)
        assert result == {"name": "Test"}

    async def test_invite_cache(self, manager):
        """Test invite caching."""
        await manager.set_invite(100, {"title": "Test Invite"})
        result = await manager.get_invite(100)
        assert result == {"title": "Test Invite"}

    async def test_invalidation(self, manager):
        """Test cache invalidation."""
        await manager.set_invite(100, {"title": "Test"})
        await manager.invalidate_invite(100)
        assert await manager.get_invite(100) is None


class TestRateLimiter:
    """Test rate limiter."""

    @pytest_asyncio.fixture
    async def limiter(self):
        return RateLimiter(max_requests=5, window_seconds=1)

    async def test_basic_limiting(self, limiter):
        """Test basic rate limiting."""
        for _ in range(5):
            assert await limiter.is_allowed(1) is True
        assert await limiter.is_allowed(1) is False

    async def test_window_reset(self, limiter):
        """Test window reset after time."""
        for _ in range(5):
            assert await limiter.is_allowed(1) is True
        assert await limiter.is_allowed(1) is False
        await asyncio.sleep(1.1)
        assert await limiter.is_allowed(1) is True

    async def test_different_users(self, limiter):
        """Test rate limiting per user."""
        for _ in range(5):
            assert await limiter.is_allowed(1) is True
        assert await limiter.is_allowed(1) is False
        # Different user should still be allowed
        assert await limiter.is_allowed(2) is True

    async def test_remaining(self, limiter):
        """Test remaining requests."""
        for _ in range(3):
            await limiter.is_allowed(1)
        assert await limiter.get_remaining(1) == 2

    async def test_reset(self, limiter):
        """Test manual reset."""
        for _ in range(5):
            await limiter.is_allowed(1)
        assert await limiter.is_allowed(1) is False
        await limiter.reset(1)
        assert await limiter.is_allowed(1) is True


class TestRateLimitManager:
    """Test rate limit manager."""

    @pytest_asyncio.fixture
    async def manager(self):
        return RateLimitManager()

    async def test_api_limiter(self, manager):
        """Test API rate limiter."""
        for _ in range(100):
            assert await manager.check_api(1) is True
        assert await manager.check_api(1) is False

    async def test_invite_creation_limiter(self, manager):
        """Test invite creation rate limiter."""
        for _ in range(10):
            assert await manager.check_invite_creation(1) is True
        assert await manager.check_invite_creation(1) is False


class TestValidators:
    """Test input validators."""

    def test_invite_create_valid(self):
        """Test valid invite creation request."""
        data = {
            "title": "Test Title",
            "description": "Test Description",
            "media_kind": "photo",
            "file_id": "test_file_id",
            "design": "classic",
            "type": "fun",
            "details": {}
        }
        result = InviteCreateRequest.validate(data)
        assert result.title == "Test Title"

    def test_invite_create_invalid_title(self):
        """Test invalid title length."""
        data = {
            "title": "",  # Too short
            "description": "Test Description",
            "media_kind": "photo",
            "file_id": "test_file_id",
            "design": "classic",
            "type": "fun",
            "details": {}
        }
        with pytest.raises(ValidationError) as exc:
            InviteCreateRequest.validate(data)
        assert exc.value.field == "title"

    def test_accept_request_valid(self):
        """Test valid accept request."""
        data = {"no_attempts": 5}
        result = AcceptRequest.validate(data)
        assert result.no_attempts == 5

    def test_accept_request_invalid_attempts(self):
        """Test invalid attempts count."""
        data = {"no_attempts": -1}
        with pytest.raises(ValidationError) as exc:
            AcceptRequest.validate(data)
        assert exc.value.field == "no_attempts"

    def test_unlock_gift_valid(self):
        """Test valid unlock gift request."""
        data = {"code": "1234"}
        result = UnlockGiftRequest.validate(data)
        assert result.code == "1234"

    def test_unlock_gift_invalid_code(self):
        """Test invalid gift code."""
        data = {"code": "12"}
        with pytest.raises(ValidationError) as exc:
            UnlockGiftRequest.validate(data)
        assert exc.value.field == "code"

    def test_sanitize_string(self):
        """Test string sanitization."""
        assert sanitize_string("<script>alert('xss')</script>") == "alertxss"
        assert sanitize_string("  Test  ") == "Test"
        assert sanitize_string("Test", max_length=2) == "Te"

    def test_validate_phone_number(self):
        """Test phone number validation."""
        assert validate_phone_number("+998901234567") == "998901234567"
        assert validate_phone_number("123") is None
        assert validate_phone_number("") is None

    def test_validate_user_id(self):
        """Test user ID validation."""
        assert validate_user_id(123) == 123
        assert validate_user_id("123") == 123
        assert validate_user_id(-1) is None
        assert validate_user_id("abc") is None


class TestRequestValidator:
    """Test request validator."""

    def test_validate_invite_create(self):
        """Test invite creation validation."""
        data = {
            "title": "Test",
            "description": "Test Description",
            "media_kind": "photo",
            "file_id": "test",
            "design": "classic",
            "type": "fun",
            "details": {}
        }
        result = RequestValidator.validate_invite_create(data)
        assert isinstance(result, InviteCreateRequest)

    def test_sanitize_input(self):
        """Test input sanitization."""
        data = {"title": "<script>alert('xss')</script>", "description": "Test"}
        result = RequestValidator.sanitize_input(data, ["title", "description"])
        assert "<script>" not in result["title"]

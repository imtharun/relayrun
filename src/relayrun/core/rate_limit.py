# built-in
import hashlib
from collections import defaultdict, deque
from datetime import UTC, datetime, timedelta
from typing import Protocol

# third-party
from redis.asyncio import Redis
from redis.exceptions import RedisError


class RateLimitUnavailable(RuntimeError):
    pass


class WebhookRateLimiter(Protocol):
    async def allow(self, client_key: str) -> bool: ...

    async def close(self) -> None: ...


class InMemoryWebhookRateLimiter:
    def __init__(self, requests_per_minute: int) -> None:
        self.requests_per_minute = requests_per_minute
        self._requests: dict[str, deque[datetime]] = defaultdict(deque)

    async def allow(self, client_key: str) -> bool:
        now = datetime.now(UTC)
        cutoff = now - timedelta(minutes=1)
        entries = self._requests[client_key]
        while entries and entries[0] < cutoff:
            entries.popleft()
        if len(entries) >= self.requests_per_minute:
            return False
        entries.append(now)
        return True

    async def close(self) -> None:
        return None


class RedisWebhookRateLimiter:
    def __init__(self, redis_url: str, requests_per_minute: int) -> None:
        self.requests_per_minute = requests_per_minute
        self.redis = Redis.from_url(redis_url, decode_responses=True)

    async def allow(self, client_key: str) -> bool:
        bucket = int(datetime.now(UTC).timestamp() // 60)
        client_digest = hashlib.sha256(client_key.encode()).hexdigest()[:24]
        key = f"relayrun:rate:webhook:{client_digest}:{bucket}"
        try:
            async with self.redis.pipeline(transaction=True) as pipeline:
                pipeline.incr(key)
                pipeline.expire(key, 120)
                count, _ = await pipeline.execute()
        except RedisError as exc:
            raise RateLimitUnavailable("Rate limiter is unavailable") from exc
        return int(count) <= self.requests_per_minute

    async def close(self) -> None:
        await self.redis.aclose()

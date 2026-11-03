from uuid import UUID

import redis
from redis.commands.json.path import Path

from memx.engine import BaseEngine, EngineSync
from memx.memory.redis import RedisMemory
from memx.models import RedisEngineConfig
from memx.utils import filter_kwargs


class RedisEngine(BaseEngine):
    key_prefix = "memx:session:"
    array_path = ".messages"

    def __init__(self, uri: str, setup: bool = False, ttl: int | None = None, **kwargs):
        """
        Redis memory engine.

        Args:
            uri: The Redis URI.
            setup: Check the connection to redis instance (blocking operation).
            ttl: The TTL of the keys in seconds.
        """

        sync_kwargs = filter_kwargs(redis.Redis.__init__, kwargs) | {"decode_responses": True}
        async_kwargs = filter_kwargs(redis.asyncio.Redis.__init__, kwargs) | {
            "decode_responses": True
        }

        self.sync_client = redis.Redis.from_url(uri, **sync_kwargs)
        self.async_client = redis.asyncio.Redis.from_url(uri, **async_kwargs)

        self.engine_config = RedisEngineConfig(
            prefix=self.key_prefix, array_path=self.array_path, ttl=ttl
        )

        self.sync = RedisEngineSync(self)

        if setup:
            self.start_up()  # blocking operation

    def create_session(self) -> RedisMemory:
        engine_config = RedisEngineConfig(
            prefix=self.key_prefix, array_path=self.array_path, ttl=self.engine_config.ttl
        )  # every session has its own config instance (?)
        return RedisMemory(self.async_client, self.sync_client, engine_config)

    async def get_session(self, session_id: str) -> RedisMemory | None:
        if (await self.async_client.exists(f"{self.key_prefix}{session_id}")) > 0:
            return RedisMemory(
                self.async_client, self.sync_client, self.engine_config, session_id
            )

    async def close(self) -> None:
        """Close the asynchronous Redis client."""
        await self.async_client.aclose()

    def start_up(self):
        """Check if the Redis instance is available and if RedisJSON is installed."""

        # self.sync_client.ping()
        # self.sync_client.info()
        try:
            # NOTE: Starting with Redis 8, the JSON data structure is integral to Redis.
            # https://github.com/RedisJSON/RedisJSON
            self.sync_client.get("memx")
            self.sync_client.json().get("memx", Path.root_path())
        except redis.exceptions.ConnectionError as e:
            raise RuntimeError(f"Failed to connect to Redis instance: {e}") from e
        except Exception as e:
            raise RuntimeError("RedisJSON not found") from e


class RedisEngineSync(EngineSync["RedisEngine"]):
    """Blocking namespace for RedisEngine."""

    def close(self) -> None:
        """Close the synchronous Redis client."""
        self.pe.sync_client.close()

    def get_session(self, id: str | UUID) -> RedisMemory | None:
        if self.pe.sync_client.exists(f"{self.pe.key_prefix}{id}") > 0:  # ty: ignore[unsupported-operator]
            return RedisMemory(
                self.pe.async_client, self.pe.sync_client, self.pe.engine_config, str(id)
            )

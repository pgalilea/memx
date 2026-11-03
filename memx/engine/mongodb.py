from uuid import UUID

from pymongo import AsyncMongoClient, MongoClient
from pymongo.server_api import ServerApi

from memx.engine import BaseEngine, EngineSync
from memx.memory.mongodb import MongoDBMemory


class MongoDBEngine(BaseEngine):
    def __init__(self, uri: str, database: str, collection: str, ttl: int | None = None):
        """
        MongoDB memory engine.

        Args:
            uri: The MongoDB URI.
            database: The MongoDB database name.
            collection: The MongoDB collection name.
            ttl: The TTL in seconds. If None, no TTL index will be created. Blocking operation.
        """

        self.sync_client = MongoClient(uri)
        self.async_client = AsyncMongoClient(
            uri,
            server_api=ServerApi(version="1", strict=True, deprecation_errors=True),
        )

        self.sync_db = self.sync_client[database]
        self.async_db = self.async_client.get_database(database)

        self.sync_collection = self.sync_db[collection]
        self.async_collection = self.async_db[collection]

        self.sync = MongoDBEngineSync(self)

        if ttl:
            self.start_up(ttl=ttl)  # blocking operation

    def create_session(self) -> MongoDBMemory:
        return MongoDBMemory(self.async_collection, self.sync_collection)

    async def get_session(self, session_id: str) -> MongoDBMemory | None:
        result = await self.async_collection.find_one({"session_id": session_id})

        if result:
            return MongoDBMemory(self.async_collection, self.sync_collection, session_id)

    def start_up(self, ttl: int):
        """Create the TTL index if it doesn't exist."""

        self._create_ttl_index(ttl)

    async def close(self) -> None:
        """Close the asynchronous MongoDB client."""
        await self.async_client.close()

    def _create_ttl_index(self, ttl: int):
        """
        Create the TTL index if it doesn't exist.

        Args:
            ttl: The TTL in seconds.
        """

        ttl_indexes = [
            idx for idx in self.sync_collection.list_indexes() if "expireAfterSeconds" in idx
        ]
        idx_fields = [tuple(idx["key"].keys())[0] for idx in ttl_indexes]

        for field in ["created_at"]:
            if field not in idx_fields:
                self.sync_collection.create_index(field, expireAfterSeconds=ttl)
                # print(f"Created TTL in '{self.sync_collection}' for '{field}' with {ttl} seconds")


class MongoDBEngineSync(EngineSync["MongoDBEngine"]):
    """Blocking namespace for MongoDBEngine."""

    def get_session(self, id: str | UUID) -> MongoDBMemory | None:
        """Get a memory session."""

        if self.pe.sync_collection.find_one({"session_id": str(id)}, {"_id": 1}) is not None:
            return MongoDBMemory(self.pe.async_collection, self.pe.sync_collection, str(id))

    def close(self) -> None:
        """Close the synchronous MongoDB client."""
        self.pe.sync_client.close()

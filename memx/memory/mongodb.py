from datetime import UTC, datetime

from pymongo.asynchronous.collection import AsyncCollection
from pymongo.collection import Collection

from memx.memory import BaseMemory, MemorySync
from memx.models import JSON
from memx.utils.uuid import uuid7


class MongoDBMemory(BaseMemory):
    def __init__(
        self,
        async_collection: AsyncCollection,
        sync_collection: Collection,
        session_id: str | None = None,
    ):
        self.async_collection = async_collection
        self.sync_collection = sync_collection

        self.sync = MongoDBMemorySync(self)  # to group sync methods

        if session_id:
            self._session_id = session_id
        else:
            self._session_id = str(uuid7())

    async def add(self, messages: list[JSON]) -> None:
        ts_now = datetime.now(UTC)

        await self.async_collection.find_one_and_update(
            {"session_id": self._session_id},
            {
                "$push": {"messages": {"$each": messages}},
                "$setOnInsert": {"created_at": ts_now},
                "$set": {"updated_at": ts_now},
            },
            upsert=True,
        )

    async def get(self) -> list[JSON]:
        doc = await self.async_collection.find_one({"session_id": self._session_id})

        return (doc or {}).get("messages", [])

    async def put(self, data: dict):
        await self.add([data])

    async def get_one(self) -> JSON | None:
        messages = await self.get()

        return messages[-1] if messages else None


class MongoDBMemorySync(MemorySync["MongoDBMemory"]):
    """Blocking namespace for MongoDBMemory."""

    def add(self, messages: list[JSON]) -> None:
        ts_now = datetime.now(UTC)

        self.pm.sync_collection.find_one_and_update(
            {"session_id": self.pm._session_id},
            {
                "$push": {"messages": {"$each": messages}},
                "$setOnInsert": {"created_at": ts_now},
                "$set": {"updated_at": ts_now},
            },
            upsert=True,
        )

    def get(self) -> list[JSON]:
        doc = self.pm.sync_collection.find_one({"session_id": self.pm._session_id})

        return (doc or {}).get("messages", [])

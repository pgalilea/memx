import asyncio
from pathlib import Path
import pickle

import aiofiles
from typing_extensions import deprecated

from memx.memory import BaseMemory, MemorySync
from memx.models import JSON
from memx.utils.uuid import uuid7


@deprecated("Use SQLiteMemory instead")
class DiskMemory(BaseMemory):
    def __init__(self, session_id: str | None = None, dir: str | Path | None = None):
        file_id = session_id if session_id else str(uuid7())
        file_dir = Path(dir) if dir else Path.home() / ".memx"

        self.file_path = Path(file_dir) / f"{file_id}.pkl"
        file_dir.mkdir(parents=True, exist_ok=True)

        if not self.file_path.is_file():
            with open(self.file_path, "wb") as f:
                pickle.dump([], f, protocol=pickle.HIGHEST_PROTOCOL)

        self._session_id = file_id

        self.sync = DiskMemorySync(self)  # to group sync methods

    async def add(self, messages: list[JSON]) -> None:
        # read the file
        async with aiofiles.open(self.file_path, "rb") as f:
            pickled_data = await f.read()

        stored_messages: list[JSON] = await asyncio.to_thread(pickle.loads, pickled_data)

        # extend the messages
        stored_messages.extend(messages)

        # write the file
        pickled_data = await asyncio.to_thread(
            pickle.dumps, stored_messages, protocol=pickle.HIGHEST_PROTOCOL
        )

        async with aiofiles.open(self.file_path, "wb") as f:
            await f.write(pickled_data)

    async def get(self) -> list[JSON]:
        async with aiofiles.open(self.file_path, "rb") as f:
            pickled_data = await f.read()

        stored_messages: list[JSON] = await asyncio.to_thread(pickle.loads, pickled_data)

        return stored_messages

    async def put(self, data: dict):
        await self.add([data])

    async def get_one(self) -> JSON | None:
        messages = await self.get()

        return messages[-1] if messages else None


class DiskMemorySync(MemorySync["DiskMemory"]):
    """Blocking namespace for DiskMemory."""

    def add(self, messages: list[JSON]) -> None:
        with open(self.pm.file_path, "rb") as f:
            stored_messages: list[JSON] = pickle.load(f)

        stored_messages.extend(messages)

        with open(self.pm.file_path, "wb") as f:
            pickle.dump(stored_messages, f, protocol=pickle.HIGHEST_PROTOCOL)

    def get(self) -> list[JSON]:
        with open(self.pm.file_path, "rb") as f:
            stored_messages: list[JSON] = pickle.load(f)

        return stored_messages


__memx_in_memory__: dict[str, list[JSON]] = {}


@deprecated("Use SQLiteMemory with :memory: URI instead")
class InMemory(BaseMemory):
    # TODO: add .sync just for consistency
    def __init__(self, session_id: str | None = None):
        if session_id:
            self._messages = __memx_in_memory__[session_id]
            _session_id = session_id
        else:
            _session_id = str(uuid7())
            __memx_in_memory__[_session_id] = []
            self._messages = __memx_in_memory__[_session_id]

        self._session_id = _session_id

    async def add(self, messages: list[JSON]) -> None:
        self._messages.extend(messages)

    async def get(self) -> list[JSON]:
        return self._messages

    async def put(self, data: dict):
        await self.add([data])

    async def get_one(self) -> JSON | None:
        messages = await self.get()

        return messages[-1] if messages else None

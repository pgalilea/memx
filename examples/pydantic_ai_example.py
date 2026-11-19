# Reference: https://pydantic.dev/docs/ai/core-concepts/message-history/
#
# Tested on
# pydantic-ai==2.71.0
# openai==3.55.1

import asyncio

from pydantic_ai import Agent
from pydantic_ai.messages import ModelMessagesTypeAdapter

from memx.engine.sqlite import SQLiteEngine


agent = Agent("openai:gpt-4o-mini")


async def main():
    sqlite_uri = "sqlite+aiosqlite:///message_store.db"
    engine = SQLiteEngine(sqlite_uri, "memx-messages", setup=True)
    m1 = engine.create_session()  # create a new session

    result1 = await agent.run('Where does "hello world" come from?')

    messages = ModelMessagesTypeAdapter.dump_python(result1.all_messages(), mode="json")

    await m1.add(messages)  # messages: list[JSON] must be json serializable

    session_id = m1.get_id()
    print("Messages added with session_id: ", session_id)

    m2 = await engine.get_session(session_id)  # resume the conversation from 'another' memory
    old_messages = ModelMessagesTypeAdapter.validate_python(await m2.get())

    print("Past messages:\n", old_messages)

    result2 = await agent.run(
        "Could you tell me more about the authors?", message_history=old_messages
    )
    print("\n\nContext aware result:\n", result2.output)


if __name__ == "__main__":
    asyncio.run(main())

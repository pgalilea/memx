from dataclasses import dataclass

from typing_extensions import TypeAliasType


# NOTE: probably we shouldn't include list[JSON]
# In summary; anything that can be serialized with jiter.to_json()
JSON = TypeAliasType("JSON", "dict[str, JSON] | list[JSON] | str | int | float | bool | None")


@dataclass(frozen=True)
class RedisEngineConfig:
    prefix: str
    array_path: str
    ttl: int | None = None

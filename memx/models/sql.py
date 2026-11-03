from dataclasses import dataclass


@dataclass(frozen=True)
class SQLEngineConfig:
    table: str
    add_query: str
    get_query: str

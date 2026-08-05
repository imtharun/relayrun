# built-in
from typing import Any, Protocol


class ActionExecutor(Protocol):
    async def execute(
        self,
        config: dict[str, Any],
        event_data: dict[str, Any],
    ) -> dict[str, Any]: ...


class ActionExecutionError(RuntimeError):
    pass

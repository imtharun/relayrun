# local
from relayrun.actions.base import ActionExecutor
from relayrun.actions.http import HttpRequestAction
from relayrun.actions.log import LogAction


class ActionRegistry:
    def __init__(self) -> None:
        self._executors: dict[str, ActionExecutor] = {}

    def register(self, action_type: str, executor: ActionExecutor) -> None:
        self._executors[action_type] = executor

    def get(self, action_type: str) -> ActionExecutor:
        try:
            return self._executors[action_type]
        except KeyError as exc:
            raise ValueError(f"Unknown action type: {action_type}") from exc


action_registry = ActionRegistry()
action_registry.register("log", LogAction())
action_registry.register("http_request", HttpRequestAction())

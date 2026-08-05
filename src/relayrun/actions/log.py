# built-in
import logging
from typing import Any

logger = logging.getLogger(__name__)


class LogAction:
    async def execute(
        self, config: dict[str, Any], event_data: dict[str, Any]
    ) -> dict[str, Any]:
        message = config.get("message")
        if not isinstance(message, str) or not message.strip():
            raise ValueError("Log action requires a non-empty 'message'")
        # Webhook payloads can contain customer data or credentials. Keep the
        # operational signal without copying the payload into application logs.
        logger.info(
            message,
            extra={"event_field_count": len(event_data)},
        )
        return {"logged": True, "message": message}

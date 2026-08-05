# built-in
import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

# third-party
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

# local
from relayrun.api.routes import router
from relayrun.core.config import Settings
from relayrun.core.database import SessionLocal
from relayrun.core.observability import (
    RequestContextMiddleware,
    RequestSizeMiddleware,
    WebhookRateLimitMiddleware,
    configure_logging,
)
from relayrun.core.rate_limit import (
    InMemoryWebhookRateLimiter,
    RedisWebhookRateLimiter,
)
from relayrun.services.outbox import recover_pending_dispatches


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings if settings is not None else Settings()
    configure_logging()
    limiter = (
        InMemoryWebhookRateLimiter(resolved_settings.webhook_rate_limit_per_minute)
        if resolved_settings.environment == "test"
        else RedisWebhookRateLimiter(
            str(resolved_settings.redis_url),
            resolved_settings.webhook_rate_limit_per_minute,
        )
    )

    async def sweep_outbox() -> None:
        while True:
            await asyncio.to_thread(recover_pending_dispatches, SessionLocal)
            await asyncio.sleep(resolved_settings.outbox_sweep_interval_seconds)

    @asynccontextmanager
    async def lifespan(_application: FastAPI) -> AsyncIterator[None]:
        sweep_task: asyncio.Task[None] | None = None
        if resolved_settings.outbox_sweep_interval_seconds > 0:
            sweep_task = asyncio.create_task(sweep_outbox())
        try:
            yield
        finally:
            if sweep_task is not None:
                sweep_task.cancel()
                await asyncio.gather(sweep_task, return_exceptions=True)
            await limiter.close()

    application = FastAPI(
        title=resolved_settings.app_name,
        debug=resolved_settings.debug,
        version="0.1.0",
        lifespan=lifespan,
    )
    application.state.settings = resolved_settings

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        # FastAPI's default response includes the rejected input. Omitting it
        # prevents accidentally reflecting credentials supplied in invalid data.
        errors = [
            {
                key: value
                for key, value in error.items()
                if key not in {"input", "ctx", "url"}
            }
            for error in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"detail": errors})

    application.add_middleware(RequestContextMiddleware)
    application.add_middleware(
        RequestSizeMiddleware, max_bytes=resolved_settings.max_request_size_bytes
    )
    application.add_middleware(
        WebhookRateLimitMiddleware,
        limiter=limiter,
    )
    application.include_router(router)
    return application


app = create_app()

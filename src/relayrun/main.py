# third-party
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

# local
from relayrun.api.routes import router
from relayrun.core.config import Settings
from relayrun.core.observability import (
    RequestContextMiddleware,
    RequestSizeMiddleware,
    WebhookRateLimitMiddleware,
    configure_logging,
)


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings if settings is not None else Settings()
    configure_logging()
    application = FastAPI(
        title=resolved_settings.app_name,
        debug=resolved_settings.debug,
        version="0.1.0",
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
        requests_per_minute=resolved_settings.webhook_rate_limit_per_minute,
    )
    application.include_router(router)
    return application


app = create_app()

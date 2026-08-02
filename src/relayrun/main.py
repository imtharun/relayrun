# third-party
from fastapi import FastAPI

# local
from relayrun.core.config import Settings


def health() -> dict[str, str]:
    return {"status": "ok"}


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings if settings is not None else Settings()
    app = FastAPI(title=resolved_settings.app_name, debug=resolved_settings.debug)

    app.add_api_route("/health/live", health, methods=["GET"])

    return app


app = create_app()

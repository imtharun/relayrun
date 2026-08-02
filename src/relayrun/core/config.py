# built-in
from typing import Literal

# third-party
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="RELAYRUN_")

    app_name: str = "RelayRun"
    environment: Literal["development", "test", "production"] = "development"
    debug: bool = False

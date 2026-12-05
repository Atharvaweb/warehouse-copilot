from functools import lru_cache

from pydantic import Field

from pydantic_settings import (
    BaseSettings,
    SettingsConfigDict,
)


class APISettings(BaseSettings):

    app_name: str = (
        "Warehouse Intelligence & Operations Copilot"
    )

    app_version: str = "1.0.0"

    environment: str = "development"

    api_prefix: str = "/api/v1"

    host: str = "127.0.0.1"

    port: int = Field(
        default=8000,
        ge=1,
        le=65535,
    )

    debug: bool = False

    log_level: str = "INFO"

    cors_origins: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
        ]
    )

    max_conversations: int = Field(
        default=50,
        ge=1,
        le=1000,
    )

    conversation_ttl_minutes: int = Field(
        default=120,
        ge=5,
    )

    max_concurrent_investigations: int = Field(
        default=1,
        ge=1,
        le=4,
    )

    synthetic_data: bool = True

    read_only_operations: bool = True

    model_config = SettingsConfigDict(
        env_prefix="WAREHOUSE_API_",
        case_sensitive=False,
        extra="ignore",
    )


@lru_cache(maxsize=1)
def get_api_settings() -> APISettings:

    return APISettings()
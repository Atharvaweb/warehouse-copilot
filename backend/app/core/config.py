from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict
from sqlalchemy.engine import URL


BASE_DIR = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Centralised application configuration."""

    # Application settings
    app_name: str = "Warehouse Operations Copilot"
    app_env: Literal[
        "development", "testing", "production"
    ] = "development"
    app_debug: bool = False

    # PostgreSQL settings
    db_host: str = "localhost"
    db_port: int = Field(default=5432, ge=1, le=65535)
    db_name: str = "warehouse_copilot"
    db_user: str = "warehouse_app"
    db_password: SecretStr

    # Database connection pool
    db_pool_size: int = Field(default=5, ge=1)
    db_max_overflow: int = Field(default=5, ge=0)
    db_pool_timeout: int = Field(default=30, gt=0)

    # Application timezone
    app_timezone: Literal["UTC"] = "UTC"

    # Logging
    log_level: Literal[
        "DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"
    ] = "INFO"

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
        hide_input_in_errors=True,
    )

    @property
    def database_url(self) -> URL:
        """Construct a PostgreSQL connection URL safely."""

        return URL.create(
            drivername="postgresql+psycopg",
            username=self.db_user,
            password=self.db_password.get_secret_value(),
            host=self.db_host,
            port=self.db_port,
            database=self.db_name,
        )


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return a cached application settings instance."""

    return Settings()
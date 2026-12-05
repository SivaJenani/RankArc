import os
from functools import lru_cache
import secrets
from pydantic import Field, field_validator
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
DB_PATH = (BACKEND_DIR / "rankly.db").as_posix()


def normalize_database_url(value: str) -> str:
    """Accept the plain postgres:// URL that hosts such as Neon hand out."""
    from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit
    value = (value or "").strip()
    for prefix in ("postgresql://", "postgres://"):
        if value.startswith(prefix):
            value = "postgresql+asyncpg://" + value[len(prefix):]
    if value.startswith("postgresql+asyncpg://"):
        parts = urlsplit(value)
        query = dict(parse_qsl(parts.query))
        mode = query.pop("sslmode", None)
        query.pop("channel_binding", None)
        if mode and mode != "disable" and "ssl" not in query:
            query["ssl"] = "require"
        value = urlunsplit(parts._replace(query=urlencode(query)))
    return value


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=[str(BACKEND_DIR / ".env"), ".env"],
        extra="ignore",
    )
    app_name: str = "RankArc API"
    database_url: str = f"sqlite+aiosqlite:///{DB_PATH}"
    redis_url: str = "redis://localhost:6379/0"
    backend_cors_origins: str = "http://localhost:5173"

    # Auth
    secret_key: str = Field(default_factory=lambda: secrets.token_urlsafe(32))
    algorithm: str = "HS256"
    access_token_expire_minutes: int = 10080  # 7 days

    # AI
    anthropic_api_key: str = ""

    # Files
    upload_dir: str = str(BACKEND_DIR / "uploads")

    @field_validator("database_url")
    @classmethod
    def _normalize_database_url(cls, value: str) -> str:
        return normalize_database_url(value)

    @property
    def cors_origins(self) -> list[str]:
        return [origin.strip() for origin in self.backend_cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()

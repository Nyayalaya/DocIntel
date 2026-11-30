"""Application configuration loaded from environment variables."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Centralized, validated settings for the DocIntel™ backend."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_env: Literal["development", "staging", "production", "test"] = "development"
    app_name: str = "DocIntel"
    app_version: str = "0.1.0"
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"

    # PostgreSQL
    database_url: str = Field(
        default="postgresql+asyncpg://postgres:postgres@localhost:5432/docintel"
    )
    database_sync_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/docintel"
    )
    database_pool_size: int = 5
    database_max_overflow: int = 10

    # Security & Authentication
    auth_issuer: str = "https://auth.docintel.local"
    auth_audience: str = "docintel-api"
    auth_secret_key: str = "dev-only-insecure-secret-change-in-production-32b"
    auth_algorithm: str = "HS256"
    auth_access_token_expire_minutes: int = 60
    auth_refresh_token_expire_days: int = 7
    auth_max_failed_attempts: int = 5
    auth_lockout_minutes: int = 15
    auth_cookie_secure: bool = False
    auth_dev_mode: bool = False
    bootstrap_admin_email: str = "admin@docintel.local"
    bootstrap_admin_password: str = "Admin@123456"

    # CORS
    cors_origins: str = "http://localhost:4200,http://127.0.0.1:4200"

    # Storage & Limits
    document_storage_path: str = "./storage"
    max_upload_mb: int = 25

    # Replaceable Providers (disabled by default in foundation)
    ocr_provider: str = "easyocr"
    ocr_languages: str = "hi,en"
    llm_provider: str = "none"
    embedding_provider: str = "none"
    rag_enabled: bool = False

    @field_validator("auth_secret_key")
    @classmethod
    def validate_secret_key(cls, v: str, info) -> str:
        env = info.data.get("app_env", "development")
        if env in ("staging", "production") and (
            len(v) < 32 or "CHANGE-ME" in v or "dev-only" in v
        ):
            raise ValueError(
                "AUTH_SECRET_KEY must be at least 32 characters and non-default in staging/production."
            )
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()

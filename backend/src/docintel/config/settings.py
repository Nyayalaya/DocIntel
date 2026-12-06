"""Application configuration loaded from environment variables."""

from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_ENV_FILE = Path(__file__).resolve().parents[3] / ".env"


class Settings(BaseSettings):
    """Centralized, validated settings for the DocIntel™ backend."""

    model_config = SettingsConfigDict(
        env_file=(str(_BACKEND_ENV_FILE), ".env"),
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
    storage_master_key: str = "dev-storage-master-key-change-in-production-32b"
    max_upload_mb: int = 25

    # Replaceable Providers (IDP Pipeline: Docling + PaddleOCR -> Spatial Merge -> LLM)
    ocr_provider: str = "docling_paddleocr"
    ocr_fallback_provider: str = "surya"
    ocr_languages: str = "hi,en"
    ocr_min_confidence: float = 0.80
    llm_provider: str = "gemini"
    llm_fallback_provider: str = "ollama"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    openai_api_key: str = ""
    openai_model: str = "gpt-4o-mini"
    azure_openai_endpoint: str = ""
    azure_openai_api_key: str = ""
    azure_openai_deployment: str = ""
    azure_openai_api_version: str = "2024-10-21"
    anthropic_api_key: str = ""
    anthropic_model: str = "claude-haiku-4-5"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "qwen2.5:7b"
    extraction_version: str = "idp-v1.0.0"

    # External System Callback / Webhook Delivery
    webhook_timeout_seconds: float = 10.0
    webhook_max_retries: int = 3
    webhook_signing_secret: str = "dev-webhook-secret-change-in-production"
    webhook_allow_private_urls: bool = False

    # Vector & RAG (Portable BGE-M3 + pgvector / Qdrant)
    embedding_provider: str = "none"
    bge_m3_base_url: str = "http://localhost:8080"
    bge_m3_api_key: str = ""
    bge_m3_model: str = "BAAI/bge-m3"
    bge_m3_dimensions: int = 1024
    vector_store_provider: str = "pgvector"
    qdrant_url: str = "http://localhost:6333"
    qdrant_api_key: str = ""
    qdrant_collection: str = "docintel_chunks"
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
def _cached_settings(env_mtime: float) -> Settings:
    """Cache settings keyed by backend/.env modification time."""
    return Settings()


def get_settings() -> Settings:
    """Return application settings, automatically reloading if backend/.env changes."""
    mtime = _BACKEND_ENV_FILE.stat().st_mtime if _BACKEND_ENV_FILE.exists() else 0.0
    return _cached_settings(mtime)

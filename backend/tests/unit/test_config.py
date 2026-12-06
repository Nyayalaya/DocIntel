"""Configuration validation unit tests."""

import pytest
from pydantic import ValidationError

from docintel.config.settings import Settings


def test_development_settings_load_defaults() -> None:
    cfg = Settings(_env_file=None, app_env="development")
    assert cfg.app_name == "DocIntel"
    assert cfg.api_v1_prefix == "/api/v1"
    assert cfg.rag_enabled is False
    assert "http://localhost:4200" in cfg.cors_origin_list


def test_production_rejects_default_secret_key() -> None:
    with pytest.raises(ValidationError):
        Settings(app_env="production", auth_secret_key="dev-only-insecure-secret-change-in-production-32b")


def test_production_accepts_strong_secret_key() -> None:
    cfg = Settings(
        app_env="production",
        auth_secret_key="a-very-strong-production-secret-key-over-32-chars",
    )
    assert cfg.app_env == "production"

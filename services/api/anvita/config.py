"""Runtime configuration, loaded from environment variables (prefix ANVITA_)."""

from functools import lru_cache
from typing import Literal

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="ANVITA_", env_file=".env", extra="ignore")

    env: Literal["development", "test", "production"] = "development"
    # App connection: must be a role without BYPASSRLS (see scripts/db-bootstrap.sql).
    database_url: str = "postgresql+asyncpg://anvita_app:change-me@localhost:5433/anvita"
    # Migration connection: the schema owner / admin role. Falls back to database_url.
    migration_database_url: str | None = "postgresql+asyncpg://postgres@localhost:5433/anvita"
    redis_url: str = "redis://localhost:6380/0"

    # Secrets. In production these come from a secret manager; the defaults only work outside production.
    jwt_secret: SecretStr = SecretStr("dev-only-jwt-secret-change-me-0123456789abcdef")
    # 32-byte key, base64url. Used to envelope-encrypt connection credentials at rest (AES-256-GCM).
    master_key: SecretStr = SecretStr("ZGV2LW9ubHktbWFzdGVyLWtleS0zMi1ieXRlcyEhISE=")
    access_token_ttl_seconds: int = 15 * 60
    refresh_token_ttl_seconds: int = 30 * 24 * 3600

    cors_origins: list[str] = Field(default_factory=lambda: ["http://localhost:3000", "http://localhost:3100"])
    data_region: str = "in-mumbai"

    # LLM
    llm_provider: Literal["anthropic", "mock"] = "anthropic"
    default_model: str = "claude-opus-5-5"
    default_effort: Literal["low", "medium", "high", "xhigh", "max"] = "high"
    max_agent_steps: int = 40
    max_output_tokens: int = 64000
    # Credits charged per 1M tokens (input, output). 1 credit ~= INR 0.045 on list pricing.
    credits_per_mtok_in: int = 9000
    credits_per_mtok_out: int = 45000

    # Run background jobs in the API process right after enqueue (development / tests).
    inline_jobs: bool = True
    rate_limit_per_minute: int = 240
    auth_rate_limit_per_minute: int = 10
    signup_enabled: bool = True

    def assert_production_safe(self) -> None:
        if self.env != "production":
            return
        if "dev-only" in self.jwt_secret.get_secret_value():
            raise RuntimeError("ANVITA_JWT_SECRET must be set in production")
        if self.master_key.get_secret_value() == Settings.model_fields["master_key"].default.get_secret_value():
            raise RuntimeError("ANVITA_MASTER_KEY must be set in production")


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    s.assert_production_safe()
    return s

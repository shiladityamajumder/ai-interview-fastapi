"""Settings, read from environment variables or a `.env` file."""

from functools import lru_cache
from typing import Literal, Self

from pydantic import SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

DEVELOPMENT_KEY = "local-development-key-that-is-not-a-secret"


class Settings(BaseSettings):
    # Empty variables count as unset, so Compose can pass optional ones through.
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", env_ignore_empty=True)

    environment: Literal["development", "test", "production"] = "development"
    log_level: str = "INFO"
    secret_key: SecretStr = SecretStr(DEVELOPMENT_KEY)
    database_url: str = "postgresql+asyncpg://app:app@localhost:5432/app"
    db_pool_size: int = 10
    redis_url: str = "redis://localhost:6379/0"
    rate_limits: bool = True  # turn off only for load tests

    session_days: int = 30
    code_minutes: int = 10

    smtp_host: str = "localhost"
    smtp_port: int = 1025
    smtp_username: str | None = None
    smtp_password: SecretStr | None = None
    smtp_starttls: bool = False
    mail_from: str = "no-reply@example.com"

    # "demo" returns canned results without any model, for trying the app and for tests.
    # "openai" works with every service that offers an OpenAI-compatible API.
    llm_provider: Literal["demo", "openai"] = "demo"
    llm_model: str = ""
    llm_api_key: SecretStr = SecretStr("not-needed")  # local servers accept anything
    llm_base_url: str | None = None  # None means OpenAI itself
    llm_reasoning_effort: str | None = None  # for models that think first; "none" is fastest
    llm_temperature: float | None = None  # 0 gives the steadiest results, if the model allows it
    llm_timeout_seconds: float = 120
    llm_concurrency: int = 4

    worker_concurrency: int = 4

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @model_validator(mode="after")
    def _check(self) -> Self:
        if self.llm_provider == "openai" and not self.llm_model:
            raise ValueError("LLM_MODEL is required when LLM_PROVIDER is openai")
        if self.is_production:
            key = self.secret_key.get_secret_value()
            if key == DEVELOPMENT_KEY or len(key) < 32:
                raise ValueError("SECRET_KEY must be at least 32 random characters")
            if self.llm_provider == "demo":
                raise ValueError("The demo model must not judge real candidates: set LLM_PROVIDER")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()

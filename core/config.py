# core/config.py

# =========================== #
#      Standard Libraries     #
# =========================== #
import re
import os
from pathlib import Path
from typing import Optional, List, Literal
from dotenv import load_dotenv

# =========================== #
#     Pydantic & Validation   #
# =========================== #
from pydantic_settings import BaseSettings
from pydantic import Field, field_validator, FieldValidationInfo, EmailStr

# =========================== #
#       Load Environment      #
# =========================== #
load_dotenv()

# =========================== #
#       Settings Class        #
# =========================== #


class Settings(BaseSettings):
    """
    Project-wide settings loaded from environment variables (.env).
    Postgres is enforced as the only database backend.
    """

    # ------------------ #
    # Environment Config #
    # ------------------ #
    ENVIRONMENT: Literal["development", "production", "testing"] = os.getenv("ENVIRONMENT", "development")
    PROJECT_NAME: str = os.getenv("PROJECT_NAME", "AI Interview Platform")
    API_V1_STR: str = os.getenv("API_V1_STR", "/api/v1")
    DEBUG: bool = os.getenv("DEBUG", "False").lower() in ("true", "1", "yes")
    TIMEZONE: str = os.getenv("TIMEZONE", "UTC")

    # ------------------ #
    # Paths & Directories #
    # ------------------ #
    BASE_DIR: Path = Path(__file__).resolve().parent.parent.parent
    LOG_LEVEL: str = os.getenv("LOG_LEVEL", "DEBUG")
    LOG_DIR: Path = Path(os.getenv("LOG_DIR", BASE_DIR / "logs"))
    LOG_FILE: str = os.getenv("LOG_FILE", "app.log")
    LOG_MAX_BYTES: int = int(os.getenv("LOG_MAX_BYTES", 10_000_000))
    LOG_BACKUP_COUNT: int = int(os.getenv("LOG_BACKUP_COUNT", 5))

    # ------------------ #
    # Database Settings  #
    # ------------------ #
    DATABASE_URL: str = os.getenv("DATABASE_URL", "")
    DB_POOL_SIZE: int = int(os.getenv("DB_POOL_SIZE", 20))
    DB_MAX_OVERFLOW: int = int(os.getenv("DB_MAX_OVERFLOW", 10))
    DB_POOL_TIMEOUT: int = int(os.getenv("DB_POOL_TIMEOUT", 30))
    DB_ECHO: bool = os.getenv("DB_ECHO", "False").lower() in ("true", "1", "yes")

    # ------------------ #
    # Security Settings  #
    # ------------------ #
    SECRET_KEY: str = os.getenv("SECRET_KEY", "")
    CSRF_SECRET: str = os.getenv("CSRF_SECRET", "")
    ACCESS_TOKEN_EXPIRE_MINUTES: int = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", 30))
    REFRESH_TOKEN_EXPIRE_DAYS: int = int(os.getenv("REFRESH_TOKEN_EXPIRE_DAYS", 7))
    ALGORITHM: str = os.getenv("ALGORITHM", "HS256")
    SECURE_COOKIES: bool = os.getenv("SECURE_COOKIES", "True").lower() in ("true", "1", "yes")
    HSTS_SECONDS: int = int(os.getenv("HSTS_SECONDS", 31536000))

    # ------------------ #
    # CORS Settings      #
    # ------------------ #
    CORS_ALLOWED_ORIGINS: str = Field(
        default="http://localhost:3000,http://localhost:8000", env="CORS_ALLOWED_ORIGINS"
    )
    CORS_ALLOWED_METHODS: str = Field(
        default="GET,POST,PUT,DELETE,OPTIONS", env="CORS_ALLOWED_METHODS"
    )
    CORS_ALLOWED_HEADERS: str = Field(
        default="Content-Type,Authorization", env="CORS_ALLOWED_HEADERS"
    )
    
    CORS_ALLOW_CREDENTIALS: bool = os.getenv("CORS_ALLOW_CREDENTIALS", "True").lower() in ("true", "1", "yes")
    CORS_MAX_AGE: int = int(os.getenv("CORS_MAX_AGE", 600))

    # ------------------ #
    # Rate Limiting      #
    # ------------------ #
    RATE_LIMIT_ENABLED: bool = os.getenv("RATE_LIMIT_ENABLED", "True").lower() in ("true", "1", "yes")
    RATE_LIMIT_PER_MINUTE: int = int(os.getenv("RATE_LIMIT_PER_MINUTE", 100))
    RATE_LIMIT_REDIS_URL: str = os.getenv("RATE_LIMIT_REDIS_URL", "redis://localhost:6379/1")

    # ------------------ #
    # Redis Settings     #
    # ------------------ #
    REDIS_HOST: str = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT: int = int(os.getenv("REDIS_PORT", 6379))
    REDIS_DB: int = int(os.getenv("REDIS_DB", 0))
    REDIS_URL: str = os.getenv("REDIS_URL", f"redis://{REDIS_HOST}:{REDIS_PORT}/{REDIS_DB}")
    REDIS_TIMEOUT: int = int(os.getenv("REDIS_TIMEOUT", 5))

    # ------------------ #
    # Server Settings    #
    # ------------------ #
    PORT: int = int(os.getenv("PORT", 8000))

    # ------------------ #
    # Celery Settings    #
    # ------------------ #
    CELERY_BROKER_URL: str = os.getenv("CELERY_BROKER_URL", "redis://localhost:6379/0")
    CELERY_RESULT_BACKEND: str = os.getenv("CELERY_RESULT_BACKEND", "redis://localhost:6379/0")
    CELERY_TASK_TIMEOUT: int = int(os.getenv("CELERY_TASK_TIMEOUT", 1800))

    # ------------------ #
    # Email (Gmail SMTP) #
    # ------------------ #
    SMTP_HOST: str = os.getenv("SMTP_HOST", "smtp.gmail.com")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", 587))
    SMTP_USERNAME: str = os.getenv("SMTP_USERNAME", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM_EMAIL: EmailStr = os.getenv("SMTP_FROM_EMAIL", "")
    SMTP_FROM_NAME: str = os.getenv("SMTP_FROM_NAME", PROJECT_NAME)
    SMTP_USE_TLS: bool = os.getenv("SMTP_USE_TLS", "True").lower() in ("true", "1", "yes")
    SMTP_USE_SSL: bool = os.getenv("SMTP_USE_SSL", "False").lower() in ("true", "1", "yes")

    # ------------------ #
    # Internationalization #
    # ------------------ #
    SUPPORTED_LANGUAGES: str = Field(
        default="en", env="SUPPORTED_LANGUAGES", description="Comma-separated list of supported languages"
    )
    DEFAULT_LANGUAGE: str = os.getenv("DEFAULT_LANGUAGE", "en")

    # ------------------ #
    # Meta Configuration #
    # ------------------ #
    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        case_sensitive = False
        env_nested_delimiter = "__"
        extra = "allow"

    # =========================== #
    #       Custom Validators     #
    # =========================== #
    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def validate_database_url(cls, v: Optional[str], info: FieldValidationInfo) -> str:
        """
        Ensure only PostgreSQL (asyncpg) is used.
        """
        if not v:
            raise ValueError("DATABASE_URL must be set")
        if not v.startswith("postgresql+asyncpg://"):
            raise ValueError("DATABASE_URL must use postgresql+asyncpg:// format")
        return v

    @field_validator("LOG_DIR", mode="before")
    def ensure_log_dir(cls, v: str, info: FieldValidationInfo) -> Path:
        path = Path(v)
        path.mkdir(parents=True, exist_ok=True)
        return path

    @field_validator("SECRET_KEY", "CSRF_SECRET")
    @classmethod
    def validate_secret_key(cls, v: str, info: FieldValidationInfo) -> str:
        if len(v) < 32:
            raise ValueError(f"{info.field_name} must be at least 32 characters long")
        return v

    @field_validator("CORS_ALLOWED_ORIGINS", "CORS_ALLOWED_METHODS", "CORS_ALLOWED_HEADERS", mode="before")
    def split_comma_separated(cls, v: str) -> str:
        """Keep raw env string as-is for reference."""
        return v

    def model_post_init(self, __context: Optional[dict] = None) -> None:
        """After settings are loaded, create list versions."""
        self.cors_allowed_origins = [x.strip() for x in self.CORS_ALLOWED_ORIGINS.split(",") if x.strip()]
        self.cors_allowed_methods = [x.strip() for x in self.CORS_ALLOWED_METHODS.split(",") if x.strip()]
        self.cors_allowed_headers = [x.strip() for x in self.CORS_ALLOWED_HEADERS.split(",") if x.strip()]
        self.supported_languages_list = [x.strip() for x in self.SUPPORTED_LANGUAGES.split(",") if x.strip()]

    @field_validator("DEFAULT_LANGUAGE")
    @classmethod
    def validate_default_language(cls, v: str, info: FieldValidationInfo) -> str:
        """Ensure DEFAULT_LANGUAGE is in SUPPORTED_LANGUAGES."""
        supported_languages = info.data.get("SUPPORTED_LANGUAGES", ["en"])
        if v not in supported_languages:
            raise ValueError(f"DEFAULT_LANGUAGE '{v}' must be one of SUPPORTED_LANGUAGES: {supported_languages}")
        return v

    @field_validator("RATE_LIMIT_PER_MINUTE")
    @classmethod
    def validate_rate_limit(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("RATE_LIMIT_PER_MINUTE must be positive")
        return v

    # =========================== #
    #         Helpers             #
    # =========================== #
    def get_redis_url(self) -> str:
        return self.REDIS_URL or f"redis://{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"


# =========================== #
#   Load Config Singleton     #
# =========================== #
settings = Settings()
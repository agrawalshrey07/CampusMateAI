from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]
ROOT_DIR = BASE_DIR.parent


class Settings(BaseSettings):
    """Application settings loaded from environment variables or .env files."""

    model_config = SettingsConfigDict(
        env_file=(str(ROOT_DIR / ".env"), str(BASE_DIR / ".env")),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "CampusMate AI"
    app_version: str = "0.1.0"
    app_env: str = "development"
    api_v1_prefix: str = "/api/v1"

    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # API keys must be supplied via environment variables; never hardcode secrets.
    gemini_api_key: str = Field(default="")
    gemini_model: str = "gemini-3.5-flash-lite"

    college_notice_base_url: str = "https://web.mitsgwalior.in/"
    request_timeout_seconds: int = 15

    pdf_cache_dir: Path = Field(default_factory=lambda: BASE_DIR / "data" / "pdf_cache")
    pdf_max_size_bytes: int = 15 * 1024 * 1024
    pdf_revalidation_interval_hours: int = 24
    pdf_revalidation_batch_size: int = 10
    deadline_due_soon_days: int = 7
    database_path: Path = Field(default_factory=lambda: BASE_DIR / "data" / "campusmate.db")

    @property
    def cors_origin_list(self) -> list[str]:
        """Return parsed list of allowed CORS origins."""
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def is_gemini_configured(self) -> bool:
        """Check whether a non-placeholder Gemini API key is configured."""
        key = self.gemini_api_key.strip()
        return bool(key) and key != "your_gemini_api_key_here"


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings instance."""
    return Settings()

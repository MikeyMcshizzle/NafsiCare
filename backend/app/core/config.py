"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Psychiatry AI Platform API"
    app_version: str = "0.1.0"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    # Comma-separated origins, e.g. https://your-base44-app.example
    cors_allowed_origins_raw: str = ""

    # Local development database for accounts and sessions (never patient data).
    database_path: str = str(Path(__file__).resolve().parents[2] / "nafsicare.db")
    # Comma-separated host names this API answers to.
    allowed_hosts_raw: str = "localhost,127.0.0.1"
    questions_dir: str = str(Path(__file__).resolve().parents[1] / "engine" / "questions")
    checklists_dir: str = str(Path(__file__).resolve().parents[1] / "engine" / "checklists")
    risk_terms_path: str = str(Path(__file__).resolve().parents[1] / "safety" / "risk_terms.csv")
    scheduler_enabled: bool = True
    scheduler_interval_seconds: float = 5
    session_idle_minutes: int = 30
    session_max_hours: int = 12

    # Reserved configuration for the later Langflow integration. No flows are
    # invoked by this foundation release.
    langflow_base_url: str = ""
    langflow_api_key: str = ""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    @property
    def allowed_hosts(self) -> list[str]:
        return [host.strip() for host in self.allowed_hosts_raw.split(",") if host.strip()]

    @property
    def cors_origins(self) -> list[str]:
        return [
            origin.strip()
            for origin in self.cors_allowed_origins_raw.split(",")
            if origin.strip()
        ]


@lru_cache
def get_settings() -> Settings:
    """Return cached settings so the app has one consistent configuration."""
    return Settings()

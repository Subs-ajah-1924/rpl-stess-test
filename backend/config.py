"""Konfigurasi aplikasi berbasis environment variable."""
from pathlib import Path
from pydantic import Field

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[1]


class Settings(BaseSettings):
    app_name: str = "Simulasi Sistem KRS - PoC"
    environment: str = "development"
    database_url: str = "postgresql+psycopg://siakad:siakad@127.0.0.1:5432/siakad"
    jwt_secret: str = "dev-only-change-me-32-bytes-minimum-secret"
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 480
    allowed_origins: str = ""
    benchmark_enabled: bool = Field(default=False, alias="BENCHMARK_ENABLED")
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


settings = Settings()

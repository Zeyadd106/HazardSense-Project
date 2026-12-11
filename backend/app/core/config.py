from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env", env_file_encoding="utf-8", extra="ignore"
    )

    app_name: str = "HazardSense API"
    api_prefix: str = "/api/v1"
    debug: bool = True

    database_url: str = f"sqlite:///{BASE_DIR / 'hazardsense.db'}"

    secret_key: str = "change-me-in-production-use-a-long-random-string"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7

    frontend_url: str = "http://localhost:3000"

    upload_dir: Path = BASE_DIR / "uploads"
    max_upload_size_mb: int = 200

    ai_model_path: str = ""
    ai_model_type: str = "yolo"
    ai_confidence_threshold: float = 0.5

    auth_rate_limit_per_minute: int = 10

    seed_admin_email: str = "admin@hazardsense.io"
    seed_admin_password: str = "HazardSense2026!"


@lru_cache
def get_settings() -> Settings:
    return Settings()

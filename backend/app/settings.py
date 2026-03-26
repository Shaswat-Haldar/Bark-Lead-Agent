from __future__ import annotations

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    env: Literal["dev", "test", "prod"] = "dev"
    log_level: str = "INFO"

    api_host: str = "0.0.0.0"
    api_port: int = 8000

    database_url: str = Field(default="postgresql+psycopg://postgres:postgres@localhost:5432/bark_agent")

    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/0"
    celery_result_backend: str = "redis://localhost:6379/1"

    openai_api_key: str = ""
    openai_model: str = "gpt-4.1-mini"
    openai_temperature: float = 0.3

    bark_base_url: str = "https://www.bark.com"
    bark_email: str = ""
    bark_password: str = ""
    bark_after_login_url: str = "https://www.bark.com/en/gb/buyer-requests/"

    scrape_headless: bool = True
    scrape_timeout_ms: int = 45_000
    scrape_max_leads: int = 25
    scrape_mock_on_failure: bool = True  # Seed sample leads when real scrape fails (for PoC testing)


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()


"""Settings, read from environment variables, workspace.env or the server's .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

SERVER_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = SERVER_DIR.parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(SERVER_DIR / ".env", REPO_DIR / "workspace.env"), env_file_encoding="utf-8", extra="ignore"
    )

    file_finder_mcp_host: str = "127.0.0.1"
    file_finder_mcp_port: int = 8770


@lru_cache
def get_settings() -> Settings:
    return Settings()

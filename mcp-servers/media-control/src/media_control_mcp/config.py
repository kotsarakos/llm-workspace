"""Settings, read from environment variables, workspace.env or the server's .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVER_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = SERVER_DIR.parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(SERVER_DIR / ".env", REPO_DIR / "workspace.env"), env_file_encoding="utf-8", extra="ignore"
    )

    media_control_mcp_host: str = "127.0.0.1"
    media_control_mcp_port: int = 8773
    # The loudest system volume the model can choose, so that a misunderstanding never hurts your ears.
    media_max_volume: int = Field(80, ge=1, le=100)


@lru_cache
def get_settings() -> Settings:
    return Settings()

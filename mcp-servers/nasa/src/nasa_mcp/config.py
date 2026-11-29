"""Settings, read from environment variables, workspace.env or the server's .env file."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict

SERVER_DIR = Path(__file__).resolve().parents[2]
REPO_DIR = SERVER_DIR.parents[1]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(SERVER_DIR / ".env", REPO_DIR / "workspace.env"), env_file_encoding="utf-8", extra="ignore"
    )

    nasa_mcp_host: str = "127.0.0.1"
    nasa_mcp_port: int = 8774
    # Free key from https://api.nasa.gov. SecretStr: never printed by accident.
    nasa_api_key: SecretStr = Field(default=SecretStr(""))

    @property
    def api_key(self) -> str:
        # NASA's public key works without an account, for a few requests per hour.
        return self.nasa_api_key.get_secret_value().strip() or "DEMO_KEY"


@lru_cache
def get_settings() -> Settings:
    return Settings()

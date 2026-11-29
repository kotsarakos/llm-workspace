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

    focus_mcp_host: str = "127.0.0.1"
    focus_mcp_port: int = 8772
    focus_default_minutes: float = Field(25, ge=1, le=180)
    focus_default_music: str = "lofi beats"
    focus_store: Path = Path.home() / ".local" / "state" / "llm-workspace" / "focus.json"

    # The servers this one calls, always on this computer.
    spotify_mcp_port: int = 8765
    notifications_mcp_port: int = 8767

    @property
    def spotify_url(self) -> str:
        return f"http://127.0.0.1:{self.spotify_mcp_port}/mcp"

    @property
    def notifications_url(self) -> str:
        return f"http://127.0.0.1:{self.notifications_mcp_port}/mcp"


@lru_cache
def get_settings() -> Settings:
    return Settings()

"""Focus MCP server: a timer that uses the Spotify and Notifications MCP servers, with a countdown card in the chat.

Run:  uv run focus-mcp
URL:  http://127.0.0.1:8772/mcp   (from Docker: http://host.docker.internal:8772/mcp)
"""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path

from mcp.server.apps import Apps
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import CallToolResult, ToolAnnotations

from focus_mcp.config import get_settings
from focus_mcp.peers import Peers
from focus_mcp.service import FocusService
from focus_mcp.sessions import SessionStore, start_scheduler

CARD_URI = "ui://focus/session.html"
STATE_URI = "focus://session"
apps = Apps()


@lru_cache
def get_store() -> SessionStore:
    return SessionStore(get_settings().focus_store)


@lru_cache
def get_peers() -> Peers:
    settings = get_settings()
    return Peers(settings.spotify_url, settings.notifications_url)


@lru_cache
def get_service() -> FocusService:
    settings = get_settings()
    return FocusService(
        get_store(),
        get_peers(),
        default_minutes=settings.focus_default_minutes,
        default_music=settings.focus_default_music,
    )


def _hints(title: str, *, read_only: bool = False) -> ToolAnnotations:
    return ToolAnnotations(title=title, readOnlyHint=read_only, destructiveHint=False, openWorldHint=False)


@apps.tool(
    resource_uri=CARD_URI,
    description=(
        "Start a focus (pomodoro) session: plays music on Spotify, shows a countdown in the chat, and when the time "
        "is up pauses the music and shows a desktop notification. Call once; do not also play music or set a reminder. "
        "minutes: 1 to 180, leave 0 for the default. music: what to play, leave empty for the default, 'none' for "
        "silence. task: what the user will work on, only if they said it. "
        "Example: minutes=25, music='jazz', task='Write the report'."
    ),
    annotations=_hints("Start focus"),
)
def start_focus(minutes: float = 0, music: str = "", task: str = "") -> CallToolResult:
    return get_service().start(minutes, music, task)


# The card cannot load anything by itself: no domains are allowed.
apps.add_html_resource(CARD_URI, (Path(__file__).parent / "card.html").read_text(encoding="utf-8"), name="Focus card")

server = MCPServer(
    name="focus",
    instructions="Run one focus session at a time, with music and a notification at the end.",
    extensions=[apps],
)


@server.tool(
    description="Tell how much time is left in the focus session.",
    annotations=_hints("Focus status", read_only=True),
)
def focus_status() -> str:
    return get_service().status()


@server.tool(
    description="Stop the focus session before its end and pause its music. Leave session_id empty.",
    annotations=_hints("Stop focus"),
)
def stop_focus(session_id: str = "") -> str:
    return get_service().stop(session_id)


@server.resource(STATE_URI, name="Running focus session", mime_type="application/json")
def session_state() -> str:
    return get_service().state()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    settings = get_settings()
    host, port = settings.focus_mcp_host, settings.focus_mcp_port
    allowed = {f"{h}:{port}" for h in ("127.0.0.1", "localhost", "host.docker.internal", host)}
    start_scheduler(get_store(), get_peers())
    logging.getLogger("focus_mcp").info("starting on %s:%s", host, port)
    server.run(
        transport="streamable-http",
        host=host,
        port=port,
        transport_security=TransportSecuritySettings(allowed_hosts=sorted(allowed)),
    )


if __name__ == "__main__":
    main()

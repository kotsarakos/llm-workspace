"""Media Control MCP server: declares the tools and serves them over Streamable HTTP.

Run:  uv run media-control-mcp
URL:  http://127.0.0.1:8773/mcp   (from Docker: http://host.docker.internal:8773/mcp)
"""

from __future__ import annotations

import logging
from functools import lru_cache

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from media_control_mcp import windows
from media_control_mcp.config import get_settings
from media_control_mcp.service import MediaAction, MediaService, VolumeAction

server = MCPServer(
    name="media-control",
    instructions="Control the volume and whatever is playing on the user's Windows computer, and lock it.",
)


@lru_cache
def get_service() -> MediaService:
    return MediaService(windows.run, max_volume=get_settings().media_max_volume)


def _hints(title: str, *, read_only: bool = False) -> ToolAnnotations:
    return ToolAnnotations(title=title, readOnlyHint=read_only, destructiveHint=False, openWorldHint=False)


@server.tool(
    description=(
        "Tell what is playing in any app (YouTube in the browser, Spotify, VLC...), the system volume and the apps "
        "that have sound."
    ),
    annotations=_hints("Now playing", read_only=True),
)
def now_playing() -> str:
    return get_service().now_playing()


@server.tool(
    description=(
        "Change the volume. action: 'set' = to exactly percent, 'up' or 'down' = by percent (10 if not given), "
        "'mute', 'unmute'. app: leave empty for the whole computer, or an app such as 'chrome' or 'discord'. "
        "Websites such as YouTube play in the browser, so use its name. "
        "Example: action='set', percent=30. Example: action='down', app='chrome'."
    ),
    annotations=_hints("Set volume"),
)
def set_volume(action: VolumeAction, percent: int | None = None, app: str = "") -> str:
    return get_service().set_volume(action, percent, app)


@server.tool(
    description=(
        "Play, pause or skip what is already open in any app, such as a video in the browser. action: 'play', "
        "'pause', 'next' or 'previous'. app: leave empty for whatever is playing, or an app such as 'chrome'. "
        "To find a new video use search_youtube."
    ),
    annotations=_hints("Media playback"),
)
def media(action: MediaAction, app: str = "") -> str:
    return get_service().media(action, app)


@server.tool(
    description=(
        "Find a video: opens the YouTube results in the user's browser, where the user picks one. "
        "It does not play by itself. query: the words to search for. Example: query='RAG explained'."
    ),
    annotations=ToolAnnotations(title="Search YouTube", readOnlyHint=False, destructiveHint=False, openWorldHint=True),
)
def search_youtube(query: str) -> str:
    return get_service().search_youtube(query)


@server.tool(
    description="Lock the computer's screen. Only when the user asks for it. Nothing is closed.",
    annotations=_hints("Lock computer"),
)
def lock_pc() -> str:
    return get_service().lock_pc()


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = get_settings()
    host, port = settings.media_control_mcp_host, settings.media_control_mcp_port
    allowed = {f"{h}:{port}" for h in ("127.0.0.1", "localhost", "host.docker.internal", host)}
    logging.getLogger("media_control_mcp").info("starting on %s:%s", host, port)
    server.run(
        transport="streamable-http",
        host=host,
        port=port,
        transport_security=TransportSecuritySettings(allowed_hosts=sorted(allowed)),
    )


if __name__ == "__main__":
    main()

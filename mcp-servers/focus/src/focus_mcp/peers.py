"""The other MCP servers a focus session uses. Only the calls below are possible."""

from __future__ import annotations

import logging
from typing import Any

import anyio
from mcp.client.client import Client

log = logging.getLogger("focus_mcp.peers")

# Opening Spotify and finding a device can take a while.
TIMEOUT_SECONDS = 40


class PeerError(RuntimeError):
    """Another MCP server is not running or refused the call."""


def call(target: Any, tool: str, arguments: dict[str, Any] | None = None) -> str:
    """Call one tool and return its text. target is a URL (or a server object, in tests)."""

    async def run() -> str:
        with anyio.fail_after(TIMEOUT_SECONDS):
            async with Client(target) as client:
                result = await client.call_tool(tool, arguments or {})
        text = "\n".join(part.text for part in result.content if part.type == "text")
        # The servers report expected problems as text that starts with "Failed: ".
        if result.is_error or text.startswith("Failed"):
            raise PeerError(text.removeprefix("Failed: ") or "unknown error")
        return text

    try:
        return anyio.run(run)
    except PeerError:
        raise
    except Exception as exc:
        log.warning("%s unreachable: %s", tool, type(exc).__name__)
        raise PeerError("the server is not responding") from None


class Peers:
    def __init__(self, spotify: Any, notifications: Any):
        self._spotify = spotify
        self._notifications = notifications

    def play(self, music: str) -> str:
        return call(self._spotify, "play_music", {"query": music, "kind": "playlist"})

    def pause(self) -> None:
        # Without the Spotify API, "pause" is a toggle that could start music. So pause only what is surely playing.
        if "(playing on" in call(self._spotify, "now_playing"):
            call(self._spotify, "playback", {"action": "pause"})

    def notify(self, message: str) -> None:
        call(self._notifications, "notify", {"message": message})

    def can_notify(self) -> bool:
        async def run() -> bool:
            with anyio.fail_after(5):
                async with Client(self._notifications) as client:
                    return any(tool.name == "notify" for tool in (await client.list_tools()).tools)

        try:
            return anyio.run(run)
        except Exception:
            return False

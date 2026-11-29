"""What each tool does, independent of MCP. Every method returns text for the model."""

from __future__ import annotations

import functools
import logging
import re
from collections.abc import Callable
from typing import Any, Literal
from urllib.parse import quote

from media_control_mcp.windows import ControlError

log = logging.getLogger("media_control_mcp.tools")

VolumeAction = Literal["set", "up", "down", "mute", "unmute"]
MediaAction = Literal["play", "pause", "next", "previous"]

DEFAULT_STEP = 10
MAX_TITLE = 120
MAX_SEARCH = 100


def safe(fn: Callable[..., str]) -> Callable[..., str]:
    """Turn expected failures into a short message and log the outcome (audit trail)."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs) -> str:
        try:
            result = fn(*args, **kwargs)
        except ControlError as exc:
            result = f"Failed: {exc}"
        # Titles are personal, so only the tool and its success are logged.
        log.info("tool=%s -> %s", fn.__name__, "failed" if result.startswith("Failed") else "ok")
        return result

    return wrapper


def friendly(app: str) -> str:
    """A readable name for a Windows app id: 'Spotify.exe' and 'SpotifyAB.SpotifyMusic_zpd!Spotify' are Spotify."""
    name = app.rsplit("!", 1)[-1].rsplit("\\", 1)[-1]
    name = re.sub(r"\.exe$", "", name, flags=re.IGNORECASE)
    return clean(re.sub(r"-[0-9A-F]{8,}$", "", name)) or "unknown app"


def clean(text: str) -> str:
    """One short line. Titles come from web pages, so they are not trusted."""
    text = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    return text if len(text) <= MAX_TITLE else text[: MAX_TITLE - 1] + "…"


def find_app(wanted: str, apps: list[str]) -> str:
    """The one app that is meant: an exact name wins, then a single partial match. Never a guess."""
    unique = list(dict.fromkeys(apps))
    key = wanted.casefold().strip()
    exact = [a for a in unique if key in (a.casefold(), friendly(a).casefold())]
    partial = exact or [a for a in unique if key in a.casefold()]
    if len(partial) == 1:
        return partial[0]
    names = ", ".join(sorted({friendly(a) for a in partial or unique})) or "none"
    if partial:
        raise ControlError(f"'{clean(wanted)}' matches several apps: {names}. Ask which one.")
    raise ControlError(f"No app called '{clean(wanted)}' here. Available: {names}. Websites play inside the browser.")


class MediaService:
    def __init__(self, run: Callable[[dict[str, Any]], dict[str, Any]], *, max_volume: int):
        self._run = run
        self._max_volume = max_volume

    @safe
    def now_playing(self) -> str:
        state = self._run({"op": "status"})
        lines = []
        for item in state["media"]:
            title, artist = clean(item["title"]), clean(item["artist"])
            name = f'"{title}"' + (f" by {artist}" if artist else "") if title else "(no title)"
            lines.append(f"{friendly(item['app'])}: {name} ({'playing' if item['playing'] else 'paused'})")
        lines = lines or ["Nothing is playing."]
        volume = state["volume"]
        if volume:
            lines.append(f"System volume: {volume['percent']}%" + (" (muted)" if volume["muted"] else ""))
        else:
            lines.append("No audio device found.")
        apps: dict[str, str] = {}
        for item in state["apps"]:
            apps.setdefault(friendly(item["name"]), f"{item['percent']}%" + (" muted" if item["muted"] else ""))
        if apps:
            lines.append("Apps with sound: " + ", ".join(f"{name} {level}" for name, level in apps.items()))
        return "\n".join(lines)

    @safe
    def set_volume(self, action: VolumeAction, percent: int | None = None, app: str = "") -> str:
        if action in ("mute", "unmute"):
            percent = 0
        elif action == "set":
            if percent is None or not 0 <= percent <= 100:
                raise ControlError("Give percent from 0 to 100.")
        elif action in ("up", "down"):
            percent = DEFAULT_STEP if percent is None else percent
            if not 1 <= percent <= 100:
                raise ControlError("Give percent from 1 to 100: how much to change the volume.")
        else:
            raise ControlError(f"Unknown action '{clean(str(action))}'.")
        target = ""
        if app.strip():
            target = find_app(app, [a["name"] for a in self._run({"op": "status"})["apps"]])
        # An app cannot be louder than the system volume, so only that one is limited.
        limit = 100 if target else self._max_volume
        answer = self._run({"op": "volume", "action": action, "percent": percent, "max": limit, "app": target})
        if answer.get("error"):
            raise ControlError("That app has no sound any more.")
        name = f"{friendly(target)} volume" if target else "System volume"
        result = f"{name}: {answer['percent']}%" + (" (muted)." if answer["muted"] else ".")
        wanted = {"set": percent, "up": answer["before"] + percent}.get(action, 0)
        if min(wanted, 100) > max(limit, answer["before"] if action == "up" else 0):
            result += f" Limited to {limit}% for safety; only the user can go louder, in Windows."
        return result

    @safe
    def media(self, action: MediaAction, app: str = "") -> str:
        if action not in ("play", "pause", "next", "previous"):
            raise ControlError(f"Unknown action '{clean(str(action))}'.")
        target = ""
        if app.strip():
            target = find_app(app, [m["app"] for m in self._run({"op": "status"})["media"]])
        answer = self._run({"op": "media", "action": action, "app": target})
        if answer.get("error"):
            raise ControlError("No app is playing media. Open a song or video first.")
        name = friendly(answer["app"])
        if not answer["done"]:
            raise ControlError(f"{name} does not allow '{action}' now.")
        if action == "play":
            return f"{name} is already playing." if answer["was_playing"] else f"Playing in {name}."
        if action == "pause":
            return f"Paused {name}." if answer["was_playing"] else f"{name} is already paused."
        return f"Skipped to the {action} one in {name}."

    @safe
    def search_youtube(self, query: str) -> str:
        query = " ".join("".join(c if c.isprintable() else " " for c in query).split())
        if not query:
            raise ControlError("Give the words to search for.")
        if len(query) > MAX_SEARCH:
            raise ControlError(f"The search is too long (max {MAX_SEARCH} characters).")
        url = "https://www.youtube.com/results?search_query=" + quote(query, safe="", errors="replace")
        self._run({"op": "search", "url": url})
        return f"Opened the YouTube results for '{query}' in the browser. The user picks the video: nothing plays yet."

    @safe
    def lock_pc(self) -> str:
        if not self._run({"op": "lock"}).get("done"):
            raise ControlError("Windows did not lock the screen.")
        return "The computer is locked."

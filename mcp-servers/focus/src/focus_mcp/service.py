"""What each tool does, independent of MCP."""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable
from datetime import datetime
from typing import Any

from mcp.types import CallToolResult, TextContent

from focus_mcp.peers import PeerError
from focus_mcp.sessions import (
    FocusError,
    Session,
    SessionStore,
    check_minutes,
    clean_text,
    local_now,
    new_session,
)

log = logging.getLogger("focus_mcp.tools")

# The card reads the session from here.
SESSION_KEY = "llm-workspace/focus"
NO_MUSIC = {"none", "no", "off", "silence"}


class FocusService:
    def __init__(
        self,
        store: SessionStore,
        peers,
        *,
        default_minutes: float,
        default_music: str,
        now: Callable[[], datetime] = local_now,
    ):
        self._store = store
        self._peers = peers
        self._default_minutes = default_minutes
        self._default_music = default_music
        self._now = now
        self._starting = threading.Lock()

    def _running(self) -> Session | None:
        session = self._store.get()
        # A session past its end may still be waiting for its notification.
        return session if session and session.seconds_left(self._now()) else None

    def start(self, minutes: float = 0, music: str = "", task: str = "") -> CallToolResult:
        if not self._starting.acquire(blocking=False):
            return _done("start_focus", _failed("A session is already being started."))
        try:
            result = self._start(minutes, music, task)
        except FocusError as exc:
            result = _failed(str(exc))
        finally:
            self._starting.release()
        return _done("start_focus", result)

    def _start(self, minutes: float, music: str, task: str) -> CallToolResult:
        minutes = check_minutes(minutes or self._default_minutes)
        task = clean_text(task, "task")
        music = clean_text(music, "music") or self._default_music
        running = self._running()
        if running:
            raise FocusError(
                f"A session is already running until {running.ends_at:%H:%M}. Stop it first with stop_focus."
            )
        notes = []
        music_started = False
        if music.lower() in NO_MUSIC:
            notes.append("No music.")
        else:
            try:
                note = self._peers.play(music)
                music_started = note.startswith("Playing ")
                notes.append(f"Music: {note}")
            except PeerError as exc:
                notes.append(f"Music could not start: {exc}.")
        if not self._peers.can_notify():
            notes.append("Warning: the Notifications server is not running, so the end may not be announced.")
        session = new_session(task, minutes, self._now(), music_started)
        self._store.set(session)
        return _result(
            f"Focus session started: {minutes:g} minutes, until {session.ends_at:%H:%M}. {' '.join(notes)} "
            "A card in the chat shows the countdown.",
            meta={SESSION_KEY: self._public(session)},
        )

    def status(self) -> str:
        session = self._running()
        if session is None:
            return "No focus session is running."
        left = session.seconds_left(self._now())
        amount = f"{left} seconds" if left < 60 else f"{-(-left // 60)} minutes"
        task = f" Task: {session.task}." if session.task else ""
        return f"Focus session running until {session.ends_at:%H:%M}, {amount} left.{task}"

    def stop(self, session_id: str = "") -> str:
        """Stop the running session. The card passes its own id, so an old card cannot stop a newer session."""
        session = self._running()
        if session is None or (session_id and session.id != session_id):
            return "No focus session is running."
        if self._store.take(session.id) is None:
            return "No focus session is running."
        log.info("tool=stop_focus -> ok")
        if session.music_started:
            try:
                self._peers.pause()
            except PeerError as exc:
                return f"Focus session stopped. The music could not be paused: {exc}."
        return "Focus session stopped."

    def state(self) -> str:
        """The running session as JSON, for the card."""
        session = self._running()
        return json.dumps(self._public(session) if session else {})

    def _public(self, session: Session) -> dict[str, Any]:
        return {
            "id": session.id,
            "task": session.task,
            "minutes": session.minutes,
            "endsAt": round(session.ends_at.timestamp() * 1000),
        }


def _failed(text: str) -> CallToolResult:
    return _result(f"Failed: {text}", is_error=True)


def _done(tool: str, result: CallToolResult) -> CallToolResult:
    # The task can be personal, so only the tool and its success are logged.
    log.info("tool=%s -> %s", tool, "failed" if result.is_error else "ok")
    return result


def _result(text: str, *, is_error: bool = False, meta: dict[str, Any] | None = None) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=text)], is_error=is_error, _meta=meta)

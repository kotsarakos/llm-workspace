"""The focus session: limits, storage on disk, and ending it on time. No MCP here."""

from __future__ import annotations

import json
import logging
import math
import os
import secrets
import threading
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path

log = logging.getLogger("focus_mcp.sessions")

MIN_MINUTES = 1
MAX_MINUTES = 180
MAX_TEXT = 100
MAX_ATTEMPTS = 5
RETRY = timedelta(seconds=30)
LATE_AFTER = timedelta(minutes=2)


class FocusError(ValueError):
    """The request cannot be carried out; the text is shown to the model."""


@dataclass
class Session:
    id: str
    task: str
    minutes: float
    ends: str  # ISO 8601 with UTC offset
    music_started: bool = False
    attempts: int = 0
    retry_at: str = ""

    @property
    def ends_at(self) -> datetime:
        return datetime.fromisoformat(self.ends)

    @property
    def next_try(self) -> datetime:
        return datetime.fromisoformat(self.retry_at or self.ends)

    def seconds_left(self, now: datetime) -> int:
        return max(0, math.ceil((self.ends_at - now).total_seconds()))


def local_now() -> datetime:
    return datetime.now().astimezone()


def check_minutes(minutes: float) -> float:
    if not (math.isfinite(minutes) and MIN_MINUTES <= minutes <= MAX_MINUTES):
        raise FocusError(f"A session lasts from {MIN_MINUTES} to {MAX_MINUTES} minutes.")
    return minutes


def clean_text(text: str, what: str) -> str:
    text = " ".join("".join(c if c.isprintable() else " " for c in text).split())
    if len(text) > MAX_TEXT:
        raise FocusError(f"The {what} is too long (max {MAX_TEXT} characters).")
    return text


def new_session(task: str, minutes: float, now: datetime, music_started: bool) -> Session:
    ends = now + timedelta(minutes=minutes)
    return Session(secrets.token_hex(8), task, minutes, ends.isoformat(timespec="seconds"), music_started)


class SessionStore:
    """The one current session, saved to disk so that a restart does not lose it."""

    def __init__(self, path: Path):
        self._path = path
        self._lock = threading.RLock()
        self._session: Session | None = None
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            session = Session(**json.loads(self._path.read_text(encoding="utf-8")))
            if session.ends_at.tzinfo is None or session.next_try.tzinfo is None:
                raise ValueError("time without UTC offset")
            self._session = session
        except (ValueError, TypeError) as exc:
            log.error("ignored unreadable %s (%s)", self._path, type(exc).__name__)
            self._path.unlink(missing_ok=True)

    def _save(self) -> None:
        if self._session is None:
            self._path.unlink(missing_ok=True)
            return
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as fh:
            json.dump(asdict(self._session), fh, ensure_ascii=False)
        tmp.replace(self._path)

    def get(self) -> Session | None:
        with self._lock:
            return self._session

    def set(self, session: Session) -> None:
        with self._lock:
            self._session = session
            self._save()

    def take(self, session_id: str) -> Session | None:
        """Remove the session if it is still this one. Only one caller gets it."""
        with self._lock:
            session = self._session
            if session is None or session.id != session_id:
                return None
            self._session = None
            self._save()
            return session

    def postpone(self, session_id: str, retry_at: datetime) -> None:
        with self._lock:
            if self._session and self._session.id == session_id:
                self._session.attempts += 1
                self._session.music_started = False  # paused already, so never again
                self._session.retry_at = retry_at.isoformat(timespec="seconds")
                self._save()


def finish_due(store: SessionStore, peers, now: datetime) -> bool:
    """End the session when its time is up: pause the music and notify. True once the user was notified."""
    session = store.get()
    if session is None or session.next_try > now:
        return False
    late = now - session.ends_at > LATE_AFTER
    # Long after the end, whatever is playing now was the user's choice.
    if session.music_started and not late:
        try:
            peers.pause()
        except Exception as exc:
            log.warning("could not pause the music: %s", type(exc).__name__)
    when = f" at {session.ends_at:%H:%M}" if late else ""
    task = f": {session.task}" if session.task else ""
    try:
        peers.notify(f"Focus session finished{when}{task}. Time for a break.")
    except Exception as exc:
        if session.attempts + 1 < MAX_ATTEMPTS:
            log.warning("notification failed (%s), will retry", type(exc).__name__)
            store.postpone(session.id, now + RETRY)
        else:
            log.error("notification dropped after %s attempts", MAX_ATTEMPTS)
            store.take(session.id)
        return False
    store.take(session.id)
    log.info("session finished")
    return True


def start_scheduler(store: SessionStore, peers, interval: float = 1.0) -> threading.Event:
    """Watch for the end of the session in the background. Set the returned event to stop."""
    stop = threading.Event()

    def loop() -> None:
        while not stop.wait(interval):
            try:
                finish_due(store, peers, local_now())
            except Exception:
                log.exception("scheduler error")  # keep going: the next session must still end

    threading.Thread(target=loop, name="focus", daemon=True).start()
    return stop

"""Reminders: time parsing, storage on disk, and firing when due. No MCP here."""

from __future__ import annotations

import json
import logging
import os
import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path

log = logging.getLogger("notifications_mcp.reminders")

MAX_DAYS = 365
MAX_PENDING = 100
MAX_MESSAGE = 300
MAX_ATTEMPTS = 5
RETRY_SECONDS = 30
LATE_AFTER = timedelta(minutes=2)


class ReminderError(ValueError):
    """The request cannot be carried out; the text is shown to the model."""


@dataclass
class Reminder:
    id: int
    message: str
    due: str  # ISO 8601 with UTC offset
    attempts: int = 0
    retry_at: str = ""

    @property
    def due_at(self) -> datetime:
        return datetime.fromisoformat(self.due)

    @property
    def next_try(self) -> datetime:
        return datetime.fromisoformat(self.retry_at or self.due)


def local_now() -> datetime:
    return datetime.now().astimezone()


def clean_message(message: str) -> str:
    message = " ".join(message.split())
    if not message:
        raise ReminderError("The message is empty. Say what the notification should be about.")
    if len(message) > MAX_MESSAGE:
        raise ReminderError(f"The message is too long (max {MAX_MESSAGE} characters).")
    return message


def resolve_due(now: datetime, in_minutes: float = 0, at: str = "") -> datetime:
    """Turn 'in N minutes' or a local clock time into a moment in the future."""
    at = at.strip()
    if at and in_minutes:
        raise ReminderError("Give either in_minutes or at, not both.")
    if at:
        due = _parse_at(now, at)
    elif in_minutes > 0:
        if in_minutes > MAX_DAYS * 24 * 60:
            raise ReminderError(f"Reminders can be at most {MAX_DAYS} days ahead.")
        due = now + timedelta(minutes=in_minutes)
    else:
        raise ReminderError("Give in_minutes (a positive number) or at ('HH:MM').")
    if due <= now:
        raise ReminderError("That time is in the past.")
    if due - now > timedelta(days=MAX_DAYS):
        raise ReminderError(f"Reminders can be at most {MAX_DAYS} days ahead.")
    return due


def _parse_at(now: datetime, at: str) -> datetime:
    # Local wall-clock times: the offset is worked out for the target day (daylight saving).
    try:
        clock = datetime.strptime(at, "%H:%M").time()
    except ValueError:
        pass
    else:
        wall = now.replace(tzinfo=None)
        due = datetime.combine(wall.date(), clock)
        if due <= wall:
            due += timedelta(days=1)
        return due.astimezone()
    try:
        due = datetime.fromisoformat(at)
    except ValueError:
        raise ReminderError("I can't read that time. Use 'HH:MM' (24-hour) or 'YYYY-MM-DD HH:MM'.") from None
    return due.astimezone()


def describe(reminder: Reminder, now: datetime) -> str:
    due = reminder.due_at
    minutes = max(0, round((due - now).total_seconds() / 60))
    when = f"{due:%H:%M}" if due.date() == now.date() else f"{due:%a %d %b %Y %H:%M}"
    left = (
        "less than 1 min"
        if minutes < 1
        else f"{minutes} min"
        if minutes < 120
        else f"{minutes // 60} h {minutes % 60} min"
    )
    return f"#{reminder.id} at {when} (in {left}): {reminder.message}"


class ReminderStore:
    """Pending reminders, saved to disk after every change."""

    def __init__(self, path: Path):
        self._path = path
        self._lock = threading.Lock()
        self._next_id = 1
        self._items: dict[int, Reminder] = {}
        self._load()

    def _load(self) -> None:
        if not self._path.exists():
            return
        try:
            data = json.loads(self._path.read_text(encoding="utf-8"))
            items = [Reminder(**raw) for raw in data["reminders"]]
            for item in items:
                if item.due_at.tzinfo is None or item.next_try.tzinfo is None:
                    raise ValueError("time without UTC offset")
            self._items = {item.id: item for item in items}
            self._next_id = max([int(data["next_id"]), *(i + 1 for i in self._items)])
        except (ValueError, KeyError, TypeError) as exc:
            backup = self._path.with_suffix(".corrupt.json")
            self._path.replace(backup)
            self._items = {}
            log.error("could not read %s (%s); kept a copy at %s", self._path, exc, backup)

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self._path.with_suffix(".tmp")
        data = {"next_id": self._next_id, "reminders": [asdict(r) for r in self._items.values()]}
        with os.fdopen(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600), "w", encoding="utf-8") as fh:
            json.dump(data, fh, ensure_ascii=False, indent=1)
        tmp.replace(self._path)

    def add(self, message: str, due: datetime) -> Reminder:
        with self._lock:
            if len(self._items) >= MAX_PENDING:
                raise ReminderError(f"There are already {MAX_PENDING} pending reminders. Cancel some first.")
            reminder = Reminder(self._next_id, message, due.isoformat(timespec="seconds"))
            self._next_id += 1
            self._items[reminder.id] = reminder
            self._save()
            return reminder

    def pending(self) -> list[Reminder]:
        with self._lock:
            return sorted(self._items.values(), key=lambda r: r.due_at)

    def remove(self, reminder_id: int) -> Reminder | None:
        with self._lock:
            removed = self._items.pop(reminder_id, None)
            if removed:
                self._save()
            return removed

    def postpone(self, reminder_id: int, retry_at: datetime) -> None:
        with self._lock:
            item = self._items.get(reminder_id)
            if item:
                item.attempts += 1
                item.retry_at = retry_at.isoformat(timespec="seconds")
                self._save()


def fire_due(store: ReminderStore, show: Callable[[str, str], None], now: datetime) -> int:
    """Show every due reminder. Removed only once shown, so a failure never loses it silently."""
    shown = 0
    for item in store.pending():
        if item.next_try > now:
            continue
        late = now - item.due_at > LATE_AFTER
        title = f"Missed reminder ({item.due_at:%d %b %H:%M})" if late else "Reminder"
        try:
            show(title, item.message)
        except Exception as exc:
            if item.attempts + 1 >= MAX_ATTEMPTS:
                log.error("reminder %s dropped after %s attempts: %s", item.id, MAX_ATTEMPTS, exc)
                store.remove(item.id)
            else:
                log.warning("reminder %s failed (%s), will retry", item.id, exc)
                store.postpone(item.id, now + timedelta(seconds=RETRY_SECONDS))
            continue
        store.remove(item.id)
        shown += 1
        log.info("reminder %s shown", item.id)
    return shown


def start_scheduler(store: ReminderStore, show: Callable[[str, str], None], interval: float = 1.0) -> threading.Event:
    """Check for due reminders in the background. Set the returned event to stop."""
    stop = threading.Event()

    def loop() -> None:
        while not stop.wait(interval):
            try:
                fire_due(store, show, local_now())
            except Exception:
                log.exception("scheduler error")  # keep going: later reminders must still fire

    threading.Thread(target=loop, name="reminders", daemon=True).start()
    return stop

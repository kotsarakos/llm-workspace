"""What each tool does, independent of MCP. Every method returns text for the model."""

from __future__ import annotations

import functools
import logging
from collections.abc import Callable
from datetime import datetime

from notifications_mcp.notifier import NotifyError
from notifications_mcp.reminders import ReminderError, ReminderStore, clean_message, describe, local_now, resolve_due

log = logging.getLogger("notifications_mcp.tools")


def safe(fn: Callable[..., str]) -> Callable[..., str]:
    """Turn expected failures into a short message and log the outcome (audit trail)."""

    @functools.wraps(fn)
    def wrapper(*args, **kwargs) -> str:
        try:
            result = fn(*args, **kwargs)
        except (ReminderError, NotifyError) as exc:
            result = f"Failed: {exc}"
        # Reminder text can be personal, so only the tool and its success are logged.
        log.info("tool=%s -> %s", fn.__name__, "failed" if result.startswith("Failed") else "ok")
        return result

    return wrapper


class NotificationService:
    def __init__(
        self,
        store: ReminderStore,
        show: Callable[[str, str], None],
        *,
        now: Callable[[], datetime] = local_now,
    ):
        self._store = store
        self._show = show
        self._now = now

    @safe
    def notify(self, message: str) -> str:
        self._show("llm-workspace", clean_message(message))
        return "Notification sent."

    @safe
    def set_reminder(self, message: str, in_minutes: float = 0, at: str = "") -> str:
        now = self._now()
        message = clean_message(message)
        return "Reminder set: " + describe(self._store.add(message, resolve_due(now, in_minutes, at)), now)

    @safe
    def list_reminders(self) -> str:
        now = self._now()
        return "\n".join(describe(r, now) for r in self._store.pending()) or "There are no pending reminders."

    @safe
    def cancel_reminder(self, reminder_id: int) -> str:
        removed = self._store.remove(reminder_id)
        if removed is None:
            raise ReminderError(f"There is no reminder #{reminder_id}. Use list_reminders to see them.")
        return f"Cancelled reminder #{removed.id}: {removed.message}"

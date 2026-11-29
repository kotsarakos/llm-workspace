"""Formatting and dates that the tools share. Values that are missing are left out, never guessed."""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

from nasa_mcp.client import NasaClient, NasaError

MAX_ITEMS = 10


def today() -> date:
    return datetime.now(UTC).date()


def number(value: Any, text: str, digits: int = 0) -> str | None:
    """Format a number into text, or None when there is no value. NASA sends some numbers as text."""
    try:
        return text.format(f"{float(value):,.{digits}f}")
    except (TypeError, ValueError):
        return None


def join(*parts: str | None) -> str:
    return ", ".join(p for p in parts if p)


def dicts(value: Any) -> list[dict]:
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def plain(text: Any) -> str:
    return " ".join(str(text or "").split())


def cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


class Source:
    """Base of the groups of tools."""

    def __init__(self, api: NasaClient, today: Callable[[], date] = today):
        self._api = api
        self._today = today

    def _date(self, text: str, earliest: date = date(1900, 1, 1), empty: date | None = None) -> date:
        text = text.strip().lower()
        if text in ("", "today"):
            return empty if empty and not text else self._today()
        if text == "yesterday":
            return self._today() - timedelta(days=1)
        try:
            day = date.fromisoformat(text)
        except ValueError:
            raise NasaError("The date must look like 2026-01-31.") from None
        if day < earliest:
            raise NasaError(f"The date must be {earliest} or later.")
        return day

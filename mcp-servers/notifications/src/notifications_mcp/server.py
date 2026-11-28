"""Notifications MCP server: declares the tools and serves them over Streamable HTTP.

Run:  uv run notifications-mcp
URL:  http://127.0.0.1:8767/mcp   (from Docker: http://host.docker.internal:8767/mcp)
"""

from __future__ import annotations

import logging
from functools import lru_cache

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from notifications_mcp import notifier
from notifications_mcp.config import get_settings
from notifications_mcp.reminders import ReminderStore, start_scheduler
from notifications_mcp.service import NotificationService

server = MCPServer(
    name="notifications",
    instructions="Show desktop notifications on the user's computer and set reminders for later.",
)


@lru_cache
def get_store() -> ReminderStore:
    return ReminderStore(get_settings().notifications_store)


@lru_cache
def get_service() -> NotificationService:
    return NotificationService(get_store(), notifier.show)


def _hints(title: str, *, read_only: bool = False) -> ToolAnnotations:
    return ToolAnnotations(title=title, readOnlyHint=read_only, destructiveHint=False, openWorldHint=False)


@server.tool(
    description=(
        "Show a desktop notification right now. For anything later ('in 10 minutes', 'at 18:30') use set_reminder."
    ),
    annotations=_hints("Notify now"),
)
def notify(message: str) -> str:
    return get_service().notify(message)


@server.tool(
    description=(
        "Remind the user later with a desktop notification. message is what to remind. Give exactly one time: "
        "in_minutes for a delay (2 hours = 120), or at for a clock time, 24-hour 'HH:MM' (or 'YYYY-MM-DD HH:MM'). "
        "Example: message='Call Maria', in_minutes=20. Example: message='Meeting', at='18:30'."
    ),
    annotations=_hints("Set reminder"),
)
def set_reminder(message: str, in_minutes: float = 0, at: str = "") -> str:
    return get_service().set_reminder(message, in_minutes, at)


@server.tool(
    description="List the pending reminders with their numbers and times.",
    annotations=_hints("List reminders", read_only=True),
)
def list_reminders() -> str:
    return get_service().list_reminders()


@server.tool(
    description="Cancel one pending reminder by its number. If the number is unknown, call list_reminders first.",
    annotations=_hints("Cancel reminder"),
)
def cancel_reminder(reminder_id: int) -> str:
    return get_service().cancel_reminder(reminder_id)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = get_settings()
    host, port = settings.notifications_mcp_host, settings.notifications_mcp_port
    allowed = {f"{h}:{port}" for h in ("127.0.0.1", "localhost", "host.docker.internal", host)}
    start_scheduler(get_store(), notifier.show)
    logging.getLogger("notifications_mcp").info("starting on %s:%s", host, port)
    server.run(
        transport="streamable-http",
        host=host,
        port=port,
        transport_security=TransportSecuritySettings(allowed_hosts=sorted(allowed)),
    )


if __name__ == "__main__":
    main()

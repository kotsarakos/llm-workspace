"""What the tool does, independent of MCP. There is no code here, or anywhere in this server, that sends email."""

from __future__ import annotations

import logging
from dataclasses import asdict
from pathlib import Path
from typing import Any

from mcp.types import CallToolResult, TextContent

from email_mcp.drafts import DraftError, load_contacts, make_draft

log = logging.getLogger("email_mcp.tools")

# The card reads the draft from here. Hosts give result metadata to the card, not to the model,
# so the addresses found in the contacts stay hidden from it.
DRAFT_KEY = "llm-workspace/draft"


def draft_email(to: str, subject: str, body: str, cc: str, contacts_path: Path) -> CallToolResult:
    try:
        draft = make_draft(to, subject, body, cc, load_contacts(contacts_path))
    except DraftError as exc:
        log.info("tool=draft_email -> failed")
        return _result(f"Failed: {exc}", is_error=True)
    # Emails are personal, so neither the recipient nor the text is logged or repeated.
    log.info("tool=draft_email -> ok")
    return _result(
        "The draft is shown to the user in an editable card in this chat. It has NOT been sent: only the user can "
        "send it, from the card. Do not repeat the draft.",
        meta={DRAFT_KEY: asdict(draft)},
    )


def _result(text: str, *, is_error: bool = False, meta: dict[str, Any] | None = None) -> CallToolResult:
    return CallToolResult(content=[TextContent(type="text", text=text)], is_error=is_error, _meta=meta)

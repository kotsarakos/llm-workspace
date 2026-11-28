"""Email MCP server: one tool that prepares a draft, shown as a card inside the chat (MCP Apps).

Run:  uv run email-mcp
URL:  http://127.0.0.1:8771/mcp   (from Docker: http://host.docker.internal:8771/mcp)
"""

from __future__ import annotations

import logging
from pathlib import Path

from mcp.server.apps import Apps
from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import CallToolResult, ToolAnnotations

from email_mcp import service
from email_mcp.config import get_settings

CARD_URI = "ui://email/draft.html"
settings = get_settings()
apps = Apps()


@apps.tool(
    resource_uri=CARD_URI,
    description=(
        "Prepare an email draft and show it to the user in the chat, where they edit it and send it themselves. "
        "It is never sent automatically. to = email addresses or contact names, separated by commas. "
        "Never invent an address: if the user gave only a name, pass the name. "
        "Write the subject and body in the language the user wants. Call once per email."
    ),
    annotations=ToolAnnotations(title="Draft email", readOnlyHint=True, destructiveHint=False, openWorldHint=False),
)
def draft_email(to: str, subject: str, body: str, cc: str = "") -> CallToolResult:
    return service.draft_email(to, subject, body, cc, settings.email_contacts)


# No domains are allowed for the card, so it cannot load or send anything by itself.
apps.add_html_resource(CARD_URI, (Path(__file__).parent / "card.html").read_text(encoding="utf-8"), name="Email draft")

server = MCPServer(
    name="email",
    instructions="Prepare an email for the user to review. It cannot send, read or search email.",
    extensions=[apps],
)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    host, port = settings.email_mcp_host, settings.email_mcp_port
    allowed = {f"{h}:{port}" for h in ("127.0.0.1", "localhost", "host.docker.internal", host)}
    logging.getLogger("email_mcp").info("starting on %s:%s", host, port)
    server.run(
        transport="streamable-http",
        host=host,
        port=port,
        transport_security=TransportSecuritySettings(allowed_hosts=sorted(allowed)),
    )


if __name__ == "__main__":
    main()

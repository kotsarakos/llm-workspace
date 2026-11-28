"""File finder MCP server: one read-only tool, served over Streamable HTTP.

Run:  uv run file-finder-mcp
URL:  http://127.0.0.1:8770/mcp   (from Docker: http://host.docker.internal:8770/mcp)
"""

from __future__ import annotations

import logging

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from file_finder_mcp import service
from file_finder_mcp.config import get_settings

server = MCPServer(
    name="file-finder",
    instructions="Find where the user's files are saved. It cannot open, change or delete files.",
)


@server.tool(
    description=(
        "Find where a file or folder is saved on the user's computer. name = the words the user remembers from the "
        "file name, in the user's language, without words like 'file' or 'my' (may be empty). "
        "kind = type of file. days = only files changed in the last N days (last week = 7), 0 = any time. "
        "Example: name='cv', kind='document'. Example: kind='image', days=3. Show the user the full paths."
    ),
    annotations=ToolAnnotations(
        title="Find file", readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
    ),
)
def find_file(name: str = "", kind: service.Kind = "any", days: int = 0) -> str:
    return service.find_file(name, kind, days)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = get_settings()
    host, port = settings.file_finder_mcp_host, settings.file_finder_mcp_port
    allowed = {f"{h}:{port}" for h in ("127.0.0.1", "localhost", "host.docker.internal", host)}
    logging.getLogger("file_finder_mcp").info("starting on %s:%s", host, port)
    server.run(
        transport="streamable-http",
        host=host,
        port=port,
        transport_security=TransportSecuritySettings(allowed_hosts=sorted(allowed)),
    )


if __name__ == "__main__":
    main()

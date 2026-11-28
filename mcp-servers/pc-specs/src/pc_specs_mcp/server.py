"""PC specs MCP server: one read-only tool, served over Streamable HTTP.

Run:  uv run pc-specs-mcp
URL:  http://127.0.0.1:8768/mcp   (from Docker: http://host.docker.internal:8768/mcp)
"""

from __future__ import annotations

import logging

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from pc_specs_mcp import service
from pc_specs_mcp.config import get_settings

server = MCPServer(
    name="pc-specs",
    instructions="Read the hardware specs and current state of the user's computer. It cannot change anything.",
)


@server.tool(
    description=(
        "Read the specs of the user's own computer: RAM, processor, graphics, disks and free space, battery, screen, "
        "model and Windows version. Read-only. part chooses what to read: memory = RAM, cpu = processor, "
        "gpu = graphics card, storage = disks, battery, display = screen, system = model and Windows, all = everything."
    ),
    annotations=ToolAnnotations(
        title="PC specs", readOnlyHint=True, destructiveHint=False, idempotentHint=True, openWorldHint=False
    ),
)
def get_pc_specs(part: service.Part = "all") -> str:
    return service.get_pc_specs(part)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    settings = get_settings()
    host, port = settings.pc_specs_mcp_host, settings.pc_specs_mcp_port
    allowed = {f"{h}:{port}" for h in ("127.0.0.1", "localhost", "host.docker.internal", host)}
    logging.getLogger("pc_specs_mcp").info("starting on %s:%s", host, port)
    server.run(
        transport="streamable-http",
        host=host,
        port=port,
        transport_security=TransportSecuritySettings(allowed_hosts=sorted(allowed)),
    )


if __name__ == "__main__":
    main()

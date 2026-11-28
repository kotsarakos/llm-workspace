"""Weather MCP server: one read-only tool, served over Streamable HTTP.

Run:  uv run weather-mcp
URL:  http://127.0.0.1:8769/mcp   (from Docker: http://host.docker.internal:8769/mcp)
"""

from __future__ import annotations

import logging

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from weather_mcp.config import get_settings
from weather_mcp.open_meteo import OpenMeteo
from weather_mcp.service import WeatherService, When

settings = get_settings()
service = WeatherService(OpenMeteo(), settings.weather_default_city)
server = MCPServer(name="weather", instructions="Current weather and forecast up to 7 days for any place.")


@server.tool(
    description=(
        "Get the real current weather or forecast for a city. when: now = current weather, today, tomorrow, "
        "week = next 7 days. city may be in English or Greek, and may include the country: 'Paris, France'. "
        "Leave city empty only if the user did not name a place."
    ),
    annotations=ToolAnnotations(title="Weather", readOnlyHint=True, destructiveHint=False, openWorldHint=True),
)
def get_weather(city: str = "", when: When = "now") -> str:
    return service.get_weather(city, when)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # httpx logs full URLs, which hold the place the user asked about.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    host, port = settings.weather_mcp_host, settings.weather_mcp_port
    allowed = {f"{h}:{port}" for h in ("127.0.0.1", "localhost", "host.docker.internal", host)}
    logging.getLogger("weather_mcp").info("starting on %s:%s", host, port)
    server.run(
        transport="streamable-http",
        host=host,
        port=port,
        transport_security=TransportSecuritySettings(allowed_hosts=sorted(allowed)),
    )


if __name__ == "__main__":
    main()

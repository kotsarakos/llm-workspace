"""NASA MCP server: read-only tools, served over Streamable HTTP.

Run:  uv run nasa-mcp
URL:  http://127.0.0.1:8774/mcp   (from Docker: http://host.docker.internal:8774/mcp)
"""

from __future__ import annotations

import logging

from mcp.server.mcpserver import MCPServer
from mcp.server.transport_security import TransportSecuritySettings
from mcp.types import ToolAnnotations

from nasa_mcp.client import NasaClient
from nasa_mcp.config import get_settings
from nasa_mcp.earth import Collection
from nasa_mcp.exoplanets import Table
from nasa_mcp.mars import Rover
from nasa_mcp.service import NasaService
from nasa_mcp.space_weather import Notification

settings = get_settings()
service = NasaService(NasaClient(settings.api_key))
server = MCPServer(name="nasa", instructions="Real data from NASA. Answer only from what the tools return.")

PERIOD = " Dates are YYYY-MM-DD. Empty = the last 7 days, at most 60 days."


def _tool(title: str, description: str):
    annotations = ToolAnnotations(title=title, readOnlyHint=True, destructiveHint=False, openWorldHint=True)
    return server.tool(description=description, annotations=annotations)


def _weather(tool: str, path: str, start_date: str, end_date: str, kind: str = "") -> str:
    return service.run(tool, lambda: service.space_weather(path, start_date, end_date, kind))


# --- Astronomy Picture of the Day ---


@_tool(
    "Picture of the day",
    "Get NASA's Astronomy Picture of the Day with its explanation. date is YYYY-MM-DD, empty = today. "
    "count = 1 to 5 random pictures instead. Include the returned markdown image in the answer.",
)
def get_astronomy_picture_of_day(date: str = "", count: int = 0) -> str:
    return service.run("get_astronomy_picture_of_day", lambda: service.picture(date, count))


# --- asteroids ---


@_tool(
    "Asteroids near Earth",
    "List the asteroids that pass near Earth, closest first. Dates are YYYY-MM-DD. Empty start_date = today, "
    "empty end_date = the same day. At most 7 days.",
)
def get_asteroids_feed(start_date: str = "", end_date: str = "") -> str:
    return service.run("get_asteroids_feed", lambda: service.asteroids_feed(start_date, end_date))


@_tool(
    "Asteroid",
    "Get size, danger, orbit and next passes of one asteroid. asteroid_id is the id from the other asteroid tools, "
    "or the asteroid's number, e.g. 99942 for Apophis.",
)
def get_asteroid_lookup(asteroid_id: str) -> str:
    return service.run("get_asteroid_lookup", lambda: service.asteroid(asteroid_id))


@_tool("Asteroid catalogue", "Browse NASA's catalogue of near-Earth asteroids, 10 per page, page starts at 0.")
def browse_asteroids(page: int = 0) -> str:
    return service.run("browse_asteroids", lambda: service.browse_asteroids(page))


# --- space weather ---


@_tool("Coronal mass ejections", "Get eruptions of the Sun (CME) and whether they may reach Earth." + PERIOD)
def get_coronal_mass_ejection(start_date: str = "", end_date: str = "") -> str:
    return _weather("get_coronal_mass_ejection", "CME", start_date, end_date)


@_tool("Geomagnetic storms", "Get geomagnetic storms with their Kp index. Use it for auroras too." + PERIOD)
def get_geomagnetic_storm(start_date: str = "", end_date: str = "") -> str:
    return _weather("get_geomagnetic_storm", "GST", start_date, end_date)


@_tool("Solar flares", "Get solar flares with their class." + PERIOD)
def get_solar_flare(start_date: str = "", end_date: str = "") -> str:
    return _weather("get_solar_flare", "FLR", start_date, end_date)


@_tool("Solar energetic particles", "Get solar energetic particle (radiation) events." + PERIOD)
def get_solar_energetic_particle(start_date: str = "", end_date: str = "") -> str:
    return _weather("get_solar_energetic_particle", "SEP", start_date, end_date)


@_tool("Magnetopause crossings", "Get magnetopause crossing events." + PERIOD)
def get_magnetopause_crossing(start_date: str = "", end_date: str = "") -> str:
    return _weather("get_magnetopause_crossing", "MPC", start_date, end_date)


@_tool("Radiation belt", "Get radiation belt enhancement events." + PERIOD)
def get_radiation_belt_enhancement(start_date: str = "", end_date: str = "") -> str:
    return _weather("get_radiation_belt_enhancement", "RBE", start_date, end_date)


@_tool("High speed streams", "Get high speed streams of the solar wind." + PERIOD)
def get_high_speed_stream(start_date: str = "", end_date: str = "") -> str:
    return _weather("get_high_speed_stream", "HSS", start_date, end_date)


@_tool("Solar wind simulations", "Get WSA-ENLIL solar wind simulations and expected impacts on Earth." + PERIOD)
def get_wsa_enlil_simulation(start_date: str = "", end_date: str = "") -> str:
    return _weather("get_wsa_enlil_simulation", "WSAEnlilSimulations", start_date, end_date)


@_tool(
    "Space weather notifications",
    "Get NASA's space weather notifications: an overview of everything. notification_type limits it to one kind; "
    "report = weekly summaries." + PERIOD,
)
def get_notifications(start_date: str = "", end_date: str = "", notification_type: Notification = "all") -> str:
    return _weather("get_notifications", "notifications", start_date, end_date, notification_type)


# --- Earth ---


@_tool(
    "Landsat picture",
    "Get a Landsat satellite picture of a place on Earth, by coordinates. date is YYYY-MM-DD and gives the newest "
    "picture up to that day; empty = the clearest of the last 60 days. dim = width in degrees, 0.1 is about 11 km. "
    "Include the returned markdown image in the answer.",
)
def get_earth_imagery(lat: float, lon: float, date: str = "", dim: float = 0.1) -> str:
    return service.run("get_earth_imagery", lambda: service.earth_imagery(lat, lon, date, dim))


@_tool(
    "Landsat dates",
    "List the Landsat pictures of a place around a date (YYYY-MM-DD, empty = today), with their cloud cover.",
)
def get_earth_assets(lat: float, lon: float, date: str = "") -> str:
    return service.run("get_earth_assets", lambda: service.earth_assets(lat, lon, date))


@_tool(
    "Earth from space",
    "Get the newest photos of the whole Earth from space (EPIC camera). "
    "Include one of the returned markdown images in the answer.",
)
def get_epic_imagery(collection: Collection = "natural") -> str:
    return service.run("get_epic_imagery", lambda: service.epic(collection))


@_tool(
    "Earth from space on a date",
    "Get photos of the whole Earth from space (EPIC camera) of one day, YYYY-MM-DD. "
    "Include one of the returned markdown images in the answer.",
)
def get_epic_imagery_by_date(date: str, collection: Collection = "natural") -> str:
    return service.run("get_epic_imagery_by_date", lambda: service.epic(collection, date or "today"))


@_tool("Earth photo dates", "List the days that have photos of the whole Earth (EPIC camera).")
def get_epic_dates(collection: Collection = "natural") -> str:
    return service.run("get_epic_dates", lambda: service.epic_dates(collection))


# --- exoplanets ---


@_tool(
    "Exoplanets",
    "Search NASA's Exoplanet Archive for planets of other stars. query is an SQL condition, e.g. "
    "hostname = 'TRAPPIST-1', pl_name = 'Kepler-22 b', pl_rade < 2 and pl_orbper > 300. Columns: pl_name, hostname, "
    "disc_year, discoverymethod, pl_orbper (days), pl_rade and pl_bmasse (Earth = 1), pl_eqt (kelvin), "
    "sy_dist (parsec). Other tables: cumulative or koi (Kepler candidates), tce.",
)
def get_exoplanet_data(query: str = "", table: Table = "exoplanets") -> str:
    return service.run("get_exoplanet_data", lambda: service.exoplanets(query, table))


# --- Mars ---


@_tool(
    "Mars rover photos",
    "Get photos taken by a Mars rover. Give sol (Martian day since landing) or earth_date (YYYY-MM-DD), or neither "
    "for the newest. camera: FHAZ, RHAZ, MAST, NAVCAM, for curiosity also CHEMCAM, MAHLI, MARDI, for perseverance "
    "also SUPERCAM, WATSON. Include some of the returned markdown images in the answer.",
)
def get_mars_rover_photos(
    rover_name: Rover, sol: int | None = None, earth_date: str = "", camera: str = "", page: int = 1
) -> str:
    return service.run("get_mars_rover_photos", lambda: service.mars_photos(rover_name, sol, earth_date, camera, page))


@_tool("Mars rover mission", "Get mission facts of a Mars rover: launch, landing, newest photos and photo counts.")
def get_mars_rover_manifest(rover_name: Rover) -> str:
    return service.run("get_mars_rover_manifest", lambda: service.mars_manifest(rover_name))


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    # httpx logs full URLs, which hold what the user asked about.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    host, port = settings.nasa_mcp_host, settings.nasa_mcp_port
    allowed = {f"{h}:{port}" for h in ("127.0.0.1", "localhost", "host.docker.internal", host)}
    logging.getLogger("nasa_mcp").info("starting on %s:%s", host, port)
    server.run(
        transport="streamable-http",
        host=host,
        port=port,
        transport_security=TransportSecuritySettings(allowed_hosts=sorted(allowed)),
    )


if __name__ == "__main__":
    main()

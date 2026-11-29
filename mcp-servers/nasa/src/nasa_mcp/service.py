"""Everything the tools do, independent of MCP. Each group of tools is in its own module."""

from __future__ import annotations

import logging
from collections.abc import Callable

from nasa_mcp.asteroids import Asteroids
from nasa_mcp.client import NasaError
from nasa_mcp.earth import Earth
from nasa_mcp.exoplanets import Exoplanets
from nasa_mcp.mars import Mars
from nasa_mcp.pictures import Pictures
from nasa_mcp.space_weather import SpaceWeather

log = logging.getLogger("nasa_mcp.tools")


class NasaService(Pictures, Asteroids, SpaceWeather, Earth, Exoplanets, Mars):
    def run(self, tool: str, action: Callable[[], str]) -> str:
        """Run a tool; every failure becomes a short text the model can pass on."""
        try:
            result = action()
        except NasaError as exc:
            result = f"Failed: {exc}"
        except (KeyError, TypeError, ValueError, AttributeError, IndexError) as exc:
            log.warning("unexpected answer: %s", type(exc).__name__)
            result = "Failed: NASA returned an answer in an unexpected form."
        # What was asked is not logged.
        log.info("tool=%s -> %s", tool, "failed" if result.startswith("Failed") else "ok")
        return result

"""HTTP client for NASA. Fixed hosts only, and the key only ever goes to api.nasa.gov, in a header.

NASA repeats the key inside some answers (links of the asteroid service). It is removed here, and
service.py only picks single fields out of the answers.
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from typing import Any

import httpx

log = logging.getLogger("nasa_mcp.client")

NASA_URL = "https://api.nasa.gov"
PICTURE_URL = "https://science.nasa.gov/wp-json/wp/v2/image-article"
EXOPLANET_URL = "https://exoplanetarchive.ipac.caltech.edu/TAP/sync"
CURIOSITY_URL = "https://mars.nasa.gov/api/v1/raw_image_items/"
PERSEVERANCE_URL = "https://mars.nasa.gov/rss/api/"
LIBRARY_URL = "https://images-api.nasa.gov/search"
LANDSAT_URL = "https://cmr.earthdata.nasa.gov/search/granules.json"
CACHE_SECONDS = 600
CACHE_SIZE = 32


class NasaError(RuntimeError):
    """The request cannot be answered; the text is shown to the model."""


class NasaClient:
    def __init__(
        self,
        api_key: str,
        client: httpx.Client | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
    ):
        self._api_key = api_key
        self._client = client or httpx.Client(timeout=30, follow_redirects=False)
        self._clock = clock
        self._cache: dict[str, tuple[float, Any]] = {}

    def nasa(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return self._get(NASA_URL + path, params or {}, {"X-Api-Key": self._api_key})

    def public(self, url: str, params: dict[str, Any]) -> Any:
        """One of NASA's services that need no key. url is one of the constants above."""
        return self._get(url, params, {})

    def _get(self, url: str, params: dict[str, Any], headers: dict[str, str]) -> Any:
        key = str(httpx.URL(url, params=params))
        hit = self._cache.get(key)
        if hit and self._clock() - hit[0] < CACHE_SECONDS:
            return hit[1]
        try:
            response = self._client.get(url, params=params, headers=headers)
        except httpx.TimeoutException:
            raise NasaError("NASA did not answer in time. Try again later.") from None
        except httpx.HTTPError as exc:
            log.warning("request failed: %s", type(exc).__name__)
            raise NasaError("Could not reach NASA. Check the internet connection.") from None
        status = response.status_code
        if status != 200:
            log.warning("HTTP %s", status)
            raise NasaError(_explain(status, self._api_key == "DEMO_KEY"))
        try:
            # NASA repeats the key inside some answers: remove it before anything else can see it.
            data = json.loads(response.text.replace(self._api_key, "[key]"))
        except ValueError:
            raise NasaError("NASA returned an unreadable answer. Try again later.") from None
        if len(self._cache) >= CACHE_SIZE:
            self._cache.pop(next(iter(self._cache)))
        self._cache[key] = (self._clock(), data)
        return data


def _explain(status: int, demo_key: bool) -> str:
    if status == 429:
        hint = " Set NASA_API_KEY in workspace.env for a higher limit." if demo_key else ""
        return "NASA's hourly request limit was reached. Try again later." + hint
    if status == 403:
        return "NASA rejected the API key. Check NASA_API_KEY in workspace.env."
    if status in (400, 404):
        # Also what NASA sends while one of its services is missing, so it must not read as "nothing happened".
        return "NASA could not find this, or that service is unavailable right now."
    return "NASA's service has a problem right now. Try again later."

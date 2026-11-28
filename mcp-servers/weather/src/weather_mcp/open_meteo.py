"""Open-Meteo client: place search and forecast. No account or API key needed.

Only the place name and its coordinates are sent, always to the two fixed hosts below.
"""

from __future__ import annotations

import logging
import time
import unicodedata
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

import httpx

log = logging.getLogger("weather_mcp.open_meteo")

GEOCODING_URL = "https://geocoding-api.open-meteo.com/v1/search"
FORECAST_URL = "https://api.open-meteo.com/v1/forecast"
MAX_CITY = 80
CACHE_SECONDS = 600
CACHE_SIZE = 64


class WeatherError(RuntimeError):
    """The request cannot be answered; the text is shown to the model."""


@dataclass(frozen=True)
class Place:
    name: str
    region: str
    country: str
    country_code: str
    latitude: float
    longitude: float

    def describe(self) -> str:
        return ", ".join(dict.fromkeys(x for x in (self.name, self.region, self.country) if x))


def _fold(text: str) -> str:
    """Lower case without accents, so 'Αθηνα' matches 'Αθήνα'."""
    return "".join(c for c in unicodedata.normalize("NFD", text.casefold()) if not unicodedata.combining(c)).strip()


def _is_greek(text: str) -> bool:
    return any("GREEK" in unicodedata.name(c, "") for c in text)


class OpenMeteo:
    def __init__(
        self,
        client: httpx.Client | None = None,
        *,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        self._client = client or httpx.Client(timeout=10, follow_redirects=False)
        self._clock = clock
        self._sleep = sleep
        self._cache: dict[str, tuple[float, dict]] = {}

    def _get(self, url: str, params: dict[str, Any]) -> dict:
        key = str(httpx.URL(url, params=params))
        hit = self._cache.get(key)
        if hit and self._clock() - hit[0] < CACHE_SECONDS:
            return hit[1]
        for attempt in range(2):
            if attempt:
                self._sleep(1)
            try:
                response = self._client.get(url, params=params)
            except httpx.HTTPError as exc:
                log.warning("request failed: %s", type(exc).__name__)
                continue
            if response.status_code == 429:
                raise WeatherError("The weather service received too many requests. Try again later.")
            try:
                data = response.json()
            except ValueError:
                log.warning("unreadable answer, HTTP %s", response.status_code)
                continue
            if response.status_code == 200 and isinstance(data, dict):
                if len(self._cache) >= CACHE_SIZE:
                    self._cache.pop(next(iter(self._cache)))
                self._cache[key] = (self._clock(), data)
                return data
            log.warning("HTTP %s", response.status_code)
        raise WeatherError("Could not reach the weather service. Check the internet connection and try again.")

    def find_place(self, city: str) -> Place:
        city = " ".join(city.split())
        if len(city) > MAX_CITY:
            raise WeatherError("That place name is too long.")
        name, *qualifiers = [part.strip() for part in city.split(",")]
        if not name:
            raise WeatherError("Which city? Ask the user, then call again with it.")
        # The service matches names in one language only.
        language = "el" if _is_greek(name) else "en"
        data = self._get(GEOCODING_URL, {"name": name, "count": 10, "language": language, "format": "json"})
        places = [_to_place(raw) for raw in data.get("results") or []]
        for wanted in (_fold(q) for q in qualifiers if q):
            places = [p for p in places if wanted in {_fold(p.region), _fold(p.country), _fold(p.country_code)}]
        if not places:
            raise WeatherError(f"No place called '{city}' was found. Check the spelling, or try the English name.")
        return places[0]  # ordered by the service, biggest match first

    def forecast(self, place: Place, days: int) -> dict:
        data = self._get(
            FORECAST_URL,
            {
                "latitude": place.latitude,
                "longitude": place.longitude,
                "timezone": "auto",
                "forecast_days": days,
                "current": "temperature_2m,apparent_temperature,relative_humidity_2m,"
                "precipitation,weather_code,wind_speed_10m",
                "daily": "weather_code,temperature_2m_max,temperature_2m_min,"
                "precipitation_probability_max,wind_speed_10m_max",
            },
        )
        if not isinstance(data.get("current"), dict) or not isinstance(data.get("daily"), dict):
            raise WeatherError("The weather service returned an incomplete answer.")
        return data


def _to_place(raw: dict) -> Place:
    return Place(
        name=str(raw.get("name") or ""),
        region=str(raw.get("admin1") or ""),
        country=str(raw.get("country") or ""),
        country_code=str(raw.get("country_code") or ""),
        latitude=float(raw["latitude"]),
        longitude=float(raw["longitude"]),
    )

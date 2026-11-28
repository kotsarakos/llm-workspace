"""What the tool does, independent of MCP. Values that are missing are left out, never guessed."""

from __future__ import annotations

import logging
from datetime import date
from typing import Any, Literal

from weather_mcp.open_meteo import OpenMeteo, WeatherError

log = logging.getLogger("weather_mcp.tools")

When = Literal["now", "today", "tomorrow", "week"]
_DAYS = {"now": 1, "today": 1, "tomorrow": 2, "week": 7}

# WMO weather codes, the standard Open-Meteo uses.
_CODES = {
    0: "clear sky",
    1: "mostly clear",
    2: "partly cloudy",
    3: "cloudy",
    45: "fog",
    48: "freezing fog",
    51: "light drizzle",
    53: "drizzle",
    55: "heavy drizzle",
    56: "light freezing drizzle",
    57: "freezing drizzle",
    61: "light rain",
    63: "rain",
    65: "heavy rain",
    66: "light freezing rain",
    67: "freezing rain",
    71: "light snow",
    73: "snow",
    75: "heavy snow",
    77: "snow grains",
    80: "light rain showers",
    81: "rain showers",
    82: "heavy rain showers",
    85: "light snow showers",
    86: "heavy snow showers",
    95: "thunderstorm",
    96: "thunderstorm with light hail",
    99: "thunderstorm with heavy hail",
}


def _part(text: str, value: Any) -> str | None:
    """Format a number into text, or None when there is no value."""
    return text.format(round(value)) if isinstance(value, (int, float)) else None


def _join(*parts: str | None) -> str:
    return ", ".join(p for p in parts if p)


def describe_now(current: dict) -> str:
    rain = current.get("precipitation")
    return "Now: " + _join(
        _CODES.get(current.get("weather_code")),
        _part("{}°C", current.get("temperature_2m")),
        _part("feels like {}°C", current.get("apparent_temperature")),
        _part("humidity {}%", current.get("relative_humidity_2m")),
        _part("wind {} km/h", current.get("wind_speed_10m")),
        f"{rain} mm of rain or snow in the last 15 minutes" if rain else None,
    )


def describe_day(daily: dict, index: int) -> str:
    def value(key: str):
        values = daily.get(key) or []
        return values[index] if index < len(values) else None

    day = value("time")
    if not day:
        raise WeatherError("There is no forecast for that day.")
    label = {0: "Today", 1: "Tomorrow"}.get(index) or f"{date.fromisoformat(day):%A}"
    return f"{label} ({day}): " + _join(
        _CODES.get(value("weather_code")),
        _part("low {}°C", value("temperature_2m_min")),
        _part("high {}°C", value("temperature_2m_max")),
        _part("chance of rain or snow {}%", value("precipitation_probability_max")),
        _part("wind up to {} km/h", value("wind_speed_10m_max")),
    )


class WeatherService:
    def __init__(self, api: OpenMeteo, default_city: str = ""):
        self._api = api
        self._default_city = default_city

    def get_weather(self, city: str = "", when: str = "now") -> str:
        try:
            result = self._get_weather(city, when)
        except WeatherError as exc:
            result = f"Failed: {exc}"
        # Places can be personal, so only the kind of request is logged.
        log.info("tool=get_weather when=%s -> %s", when, "failed" if result.startswith("Failed") else "ok")
        return result

    def _get_weather(self, city: str, when: str) -> str:
        if when not in _DAYS:
            raise WeatherError(f"Unknown time. Use one of: {', '.join(_DAYS)}.")
        place = self._api.find_place(city.strip() or self._default_city)
        data = self._api.forecast(place, _DAYS[when])
        daily = data["daily"]
        if when == "now":
            lines = [describe_now(data["current"]), describe_day(daily, 0)]
        elif when == "week":
            lines = [describe_day(daily, i) for i in range(len(daily.get("time") or []))]
        else:
            lines = [describe_day(daily, 1 if when == "tomorrow" else 0)]
        return "\n".join([f"Weather for {place.describe()}", *lines, "Source: Open-Meteo.com"])

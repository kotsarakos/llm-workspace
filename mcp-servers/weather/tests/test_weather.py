import logging

import httpx
import pytest

from weather_mcp.config import Settings
from weather_mcp.open_meteo import CACHE_SECONDS, OpenMeteo
from weather_mcp.service import WeatherService, describe_now

PLACES = [
    {"name": "Paris", "admin1": "Region A", "country": "France", "country_code": "FR", "latitude": 1, "longitude": 2},
    {
        "name": "Paris",
        "admin1": "Texas",
        "country": "United States",
        "country_code": "US",
        "latitude": 3,
        "longitude": 4,
    },
]
FORECAST = {
    "current": {"temperature_2m": 15.6, "weather_code": 80, "wind_speed_10m": 7.9, "precipitation": 0.2},
    "daily": {
        "time": [f"2026-11-{d}" for d in range(23, 30)],
        "weather_code": [80, 3, 0, 0, 0, 0, 0],
        "temperature_2m_max": [16, 10, 11, 12, 13, 14, 15],
        "temperature_2m_min": [9, 7, 7, 7, 7, 7, 7],
        "precipitation_probability_max": [100, 28, None, 0, 0, 0, 0],
        "wind_speed_10m_max": [37, 32, 1, 1, 1, 1, 1],
    },
}


class Fake:
    def __init__(self, places=PLACES, forecast=FORECAST, failures=0, status=200):
        self.requests, self.places, self.forecast = [], places, forecast
        self.failures, self.status = failures, status

    def __call__(self, request):
        self.requests.append(request)
        if self.failures:
            self.failures -= 1
            raise httpx.ConnectError("offline", request=request)
        if self.status != 200:
            return httpx.Response(self.status, json={"error": True})
        geo = request.url.host.startswith("geocoding")
        return httpx.Response(200, json={"results": self.places} if geo else self.forecast)


def make(fake, default_city="", clock=lambda: 0.0):
    client = httpx.Client(transport=httpx.MockTransport(fake))
    return WeatherService(OpenMeteo(client, clock=clock, sleep=lambda _s: None), default_city)


def test_now():
    text = make(Fake()).get_weather("Paris")
    assert text.splitlines()[0] == "Weather for Paris, Region A, France"
    assert "Now: light rain showers, 16°C, wind 8 km/h, 0.2 mm" in text
    assert "Today (2026-11-23)" in text and "Open-Meteo" in text


def test_tomorrow_and_week():
    service = make(Fake())
    assert "Tomorrow (2026-11-24): cloudy, low 7°C, high 10°C, chance of rain or snow 28%" in service.get_weather(
        "Paris", "tomorrow"
    )
    week = service.get_weather("Paris", "week")
    assert week.count("2026-11-") == 7
    assert "Wednesday (2026-11-25): clear sky, low 7°C, high 11°C, wind up to 1 km/h" in week


@pytest.mark.parametrize("qualifier", ["Texas", "united states", "US"])
def test_country_or_region_picks_the_right_place(qualifier):
    assert "Texas, United States" in make(Fake()).get_weather(f"Paris, {qualifier}")


def test_wrong_country_is_not_ignored():
    assert "No place called 'Paris, Greece'" in make(Fake()).get_weather("Paris, Greece")


def test_greek_names_search_in_greek():
    fake = Fake()
    make(fake).get_weather("Αθήνα")
    assert fake.requests[0].url.params["language"] == "el"


def test_default_city_is_used_only_when_none_is_given():
    fake = Fake()
    service = make(fake, default_city="Rome")
    service.get_weather()
    service.get_weather("Oslo")
    names = [r.url.params["name"] for r in fake.requests if "name" in r.url.params]
    assert names == ["Rome", "Oslo"]


def test_no_city_asks_the_user():
    fake = Fake()
    assert make(fake).get_weather().startswith("Failed: Which city?")
    assert fake.requests == []


@pytest.mark.parametrize(("city", "when"), [("x" * 81, "now"), ("Paris", "yesterday")])
def test_bad_input_makes_no_request(city, when):
    fake = Fake()
    assert make(fake).get_weather(city, when).startswith("Failed:")
    assert fake.requests == []


def test_unknown_place():
    assert "No place called" in make(Fake(places=[])).get_weather("qqq")


def test_city_text_cannot_change_the_request():
    fake = Fake()
    make(fake).get_weather("Paris&count=1#@evil.example/")
    assert {r.url.host for r in fake.requests} == {"geocoding-api.open-meteo.com", "api.open-meteo.com"}
    assert fake.requests[0].url.params["count"] == "10"


def test_one_retry_then_a_clear_message():
    assert make(Fake(failures=1)).get_weather("Paris").startswith("Weather for")
    assert "Could not reach" in make(Fake(failures=2)).get_weather("Paris")


@pytest.mark.parametrize(("status", "text"), [(429, "too many requests"), (500, "Could not reach")])
def test_service_errors(status, text):
    assert text in make(Fake(status=status)).get_weather("Paris")


def test_incomplete_answer():
    assert "incomplete" in make(Fake(forecast={})).get_weather("Paris")


def test_answers_are_cached_for_a_while():
    fake, now = Fake(), [0.0]
    service = make(fake, clock=lambda: now[0])
    service.get_weather("Paris")
    service.get_weather("Paris")
    assert len(fake.requests) == 2
    now[0] = CACHE_SECONDS + 1
    service.get_weather("Paris")
    assert len(fake.requests) == 4


def test_missing_values_are_left_out():
    assert describe_now({"temperature_2m": 0}) == "Now: 0°C"


def test_place_is_not_logged(caplog):
    with caplog.at_level(logging.INFO, logger="weather_mcp"):
        make(Fake()).get_weather("Paris")
    assert "tool=get_weather when=now -> ok" in caplog.text
    assert "Paris" not in caplog.text


def test_no_city_is_built_in():
    assert Settings(_env_file=None).weather_default_city == ""

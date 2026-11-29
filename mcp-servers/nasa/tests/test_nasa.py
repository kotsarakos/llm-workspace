import asyncio
import logging
from datetime import date

import httpx
import pytest

from nasa_mcp import server
from nasa_mcp.client import CACHE_SECONDS, NasaClient
from nasa_mcp.config import Settings
from nasa_mcp.mars import MISSIONS
from nasa_mcp.service import NasaService
from nasa_mcp.space_weather import DONKI

KEY = "test-key-123"
TODAY = date(2026, 11, 29)
PICTURE = {
    "date": "2026-11-29",
    "title": "A [Bright] Nebula",
    "explanation": "Gas  and dust.",
    "media_type": "image",
    "url": "https://apod.nasa.gov/image/nebula.jpg",
    "copyright": "\nSomeone\n",
}


def asteroid(name="(2026 AB)", km="1000000", hazardous=False, day="2026-11-29", body="Earth"):
    return {
        "id": "3000001",
        "name": name,
        # NASA repeats the key here.
        "links": {"self": f"http://api.nasa.gov/neo/rest/v1/neo/3000001?api_key={KEY}"},
        "estimated_diameter": {"meters": {"estimated_diameter_min": 10.4, "estimated_diameter_max": 23.2}},
        "is_potentially_hazardous_asteroid": hazardous,
        "is_sentry_object": False,
        "orbital_data": {"orbital_period": "323.6"},
        "close_approach_data": [
            {
                "close_approach_date": day,
                "close_approach_date_full": f"{day} 17:35",
                "miss_distance": {"kilometers": km, "lunar": "2.6"},
                "relative_velocity": {"kilometers_per_hour": "34810.4"},
                "orbiting_body": body,
            }
        ],
    }


class Fake:
    def __init__(self, data=None, status=200, error=None):
        self.requests, self.data, self.status, self.error = [], data, status, error

    def __call__(self, request):
        self.requests.append(request)
        if self.error:
            raise self.error("x", request=request)
        if isinstance(self.data, str):
            return httpx.Response(self.status, text=self.data)
        return httpx.Response(self.status, json=self.data)


class Tools:
    """The real tools of the server, on a fake NASA."""

    def __init__(self, fake, key=KEY, clock=lambda: 0.0):
        client = httpx.Client(transport=httpx.MockTransport(fake))
        self.service = NasaService(NasaClient(key, client, clock=clock), today=lambda: TODAY)

    def __getattr__(self, name):
        def call(*args, **kwargs):
            old, server.service = server.service, self.service
            try:
                return getattr(server, name)(*args, **kwargs)
            finally:
                server.service = old

        return call


make = Tools
WEATHER = {
    "CME": "get_coronal_mass_ejection",
    "GST": "get_geomagnetic_storm",
    "FLR": "get_solar_flare",
    "SEP": "get_solar_energetic_particle",
    "MPC": "get_magnetopause_crossing",
    "RBE": "get_radiation_belt_enhancement",
    "HSS": "get_high_speed_stream",
    "WSAEnlilSimulations": "get_wsa_enlil_simulation",
    "notifications": "get_notifications",
}
# Every tool with arguments that are fine.
CALLS = {
    "get_astronomy_picture_of_day": {},
    "get_asteroids_feed": {},
    "get_asteroid_lookup": {"asteroid_id": "99942"},
    "browse_asteroids": {},
    **{name: {} for name in WEATHER.values()},
    "get_earth_imagery": {"lat": 37.98, "lon": 23.73},
    "get_earth_assets": {"lat": 37.98, "lon": 23.73},
    "get_epic_imagery": {},
    "get_epic_imagery_by_date": {"date": "2026-11-20"},
    "get_epic_dates": {},
    "get_exoplanet_data": {},
    "get_mars_rover_photos": {"rover_name": "curiosity"},
    "get_mars_rover_manifest": {"rover_name": "curiosity"},
}


def test_all_tools_are_listed_and_read_only():
    tools = asyncio.run(server.server.list_tools())
    assert {t.name for t in tools} == set(CALLS) and len(tools) == 21
    assert all(t.annotations.read_only_hint and not t.annotations.destructive_hint for t in tools)


# --- the key ---


@pytest.mark.parametrize("name", list(CALLS))
def test_key_only_goes_to_one_host_and_only_in_a_header(name):
    fake = Fake([])
    getattr(make(fake), name)(**CALLS[name])
    assert fake.requests
    for request in fake.requests:
        assert request.url.scheme == "https" and KEY not in str(request.url)
        assert (request.headers.get("X-Api-Key") == KEY) == (request.url.host == "api.nasa.gov")


def test_key_that_nasa_repeats_does_not_reach_the_model():
    feed = {"links": {"self": f"?api_key={KEY}"}, "near_earth_objects": {"2026-11-29": [asteroid()]}}
    assert KEY not in make(Fake(feed)).get_asteroids_feed()
    assert KEY not in make(Fake(asteroid())).get_asteroid_lookup("3000001")
    page = {"links": {"self": f"?api_key={KEY}"}, "page": {"total_pages": 2}, "near_earth_objects": [asteroid()]}
    assert KEY not in make(Fake(page)).browse_asteroids()


def test_key_is_removed_from_every_field_of_an_answer():
    item = asteroid(name=f"x {KEY}", day=f"2030-01-01 {KEY}")
    feed = {"near_earth_objects": {"2026-11-29": [item]}}
    assert KEY not in make(Fake(feed)).get_asteroids_feed()
    assert KEY not in make(Fake(item)).get_asteroid_lookup("3000001")
    assert KEY not in make(Fake([{"messageBody": f"# Summary: {KEY}"}])).get_notifications()


@pytest.mark.parametrize("status", [400, 403, 404, 429, 500])
def test_key_is_not_in_errors_or_log(status, caplog):
    with caplog.at_level(logging.DEBUG, logger="nasa_mcp"):
        text = make(Fake(f"bad {KEY}", status)).get_asteroids_feed()
    assert text.startswith("Failed:")
    assert KEY not in text + caplog.text


def test_settings_hide_the_key():
    settings = Settings(_env_file=None, nasa_api_key=KEY)
    assert settings.api_key == KEY and KEY not in repr(settings)


def test_works_without_a_key():
    assert Settings(_env_file=None, nasa_api_key=" ").api_key == "DEMO_KEY"


# --- errors and cache ---


@pytest.mark.parametrize(
    ("status", "text"), [(429, "limit"), (403, "NASA_API_KEY"), (404, "unavailable"), (500, "problem")]
)
def test_http_errors(status, text):
    assert text in make(Fake({}, status)).get_notifications()


def test_limit_of_the_public_key_says_how_to_raise_it():
    assert "workspace.env" in make(Fake({}, 429), key="DEMO_KEY").get_notifications()
    assert "workspace.env" not in make(Fake({}, 429)).get_notifications()


@pytest.mark.parametrize("name", list(CALLS))
@pytest.mark.parametrize("error", [httpx.ConnectError, httpx.ReadTimeout])
def test_offline(name, error):
    assert getattr(make(Fake(error=error)), name)(**CALLS[name]).startswith("Failed:")


@pytest.mark.parametrize("name", list(CALLS))
@pytest.mark.parametrize("data", ["<html>", [], {}, None, 5, [1, "a", None], [{}], {"near_earth_objects": []}])
def test_unexpected_answers_never_crash(name, data):
    assert isinstance(getattr(make(Fake(data)), name)(**CALLS[name]), str)


def test_redirects_are_not_followed():
    fake = Fake({}, 302)
    assert make(fake).get_asteroids_feed().startswith("Failed:") and len(fake.requests) == 1


def test_cache():
    now = [0.0]
    fake = Fake({"near_earth_objects": {}})
    tools = make(fake, clock=lambda: now[0])
    tools.get_asteroids_feed()
    tools.get_asteroids_feed()
    assert len(fake.requests) == 1
    now[0] = CACHE_SECONDS + 1
    tools.get_asteroids_feed()
    assert len(fake.requests) == 2


# --- picture of the day ---

MEDIA = '<img width="9" src="https://assets.science.nasa.gov/a/nebula.jpg?w=2048&amp;h=9">'


def article(media=MEDIA, link="apod-2026-november-29-nebula", day="2026-11-29T00:05:00"):
    return {
        "date": day,
        "link": f"https://science.nasa.gov/image-article/{link}/",
        "content": {
            "rendered": f'<div class="media-detail-hero__media m">{media}</div><h1 class="x">A &#8220;Bright&#8221; [Nebula]</h1>'
            '<p class="p media-detail-hero__description"> <strong>Explanation:</strong> Gas  and <a href="x">dust</a>.'
            "<br><strong>Tomorrow&#8217;s picture: </strong>moon</p>"
            "<th>Credit:</th> <td class='a'> Image Credit: <a href='x'>Someone</a> </td>"
        },
    }


class Pictures(Fake):
    """NASA's site answers with articles, its API with something else."""

    def __init__(self, articles=None, api=None, site_status=200):
        super().__init__()
        self.articles, self.api, self.site_status = articles or [], api, site_status

    def __call__(self, request):
        self.requests.append(request)
        if request.url.host == "science.nasa.gov":
            return httpx.Response(self.site_status, json=self.articles)
        return httpx.Response(200 if self.api is not None else 500, json=self.api)


def test_picture():
    fake = Pictures([article()])
    text = make(fake).get_astronomy_picture_of_day()
    assert text.startswith("A “Bright” [Nebula] (2026-11-29)")
    assert "![A “Bright” Nebula](https://assets.science.nasa.gov/a/nebula.jpg?w=1024&h=1024)" in text
    assert "Gas and dust." in text and "Credit: Someone" in text and "moon" not in text
    assert [r.url.host for r in fake.requests] == ["science.nasa.gov"]


@pytest.mark.parametrize(
    ("size", "shown"), [("w=2014&amp;h=2048", "w=1024&h=1024"), ("w=960&amp;h=678", "w=960&h=678")]
)
def test_large_pictures_are_scaled_down(size, shown):
    media = f'<img src="https://assets.science.nasa.gov/a.jpg?{size}&amp;fit=clip">'
    assert f"a.jpg?{shown}&fit=clip)" in make(Pictures([article(media)])).get_astronomy_picture_of_day()


def test_credit_is_not_doubled():
    both = article()
    both["content"]["rendered"] = both["content"]["rendered"].replace("Image Credit:", "Image Credit & Copyright:")
    text = make(Pictures([both])).get_astronomy_picture_of_day()
    assert "\nImage Credit & Copyright: Someone\n" in text


def test_picture_of_a_date():
    other = article(link="apod-2024-march-1-other", day="2024-03-10T00:00:00")
    right = article(link="apod-2024-march-10-eclipse", day="2024-03-10T00:00:00")
    fake = Pictures([other, right])
    assert "(2024-03-10)" in make(fake).get_astronomy_picture_of_day("2024-03-10")
    params = fake.requests[0].url.params
    assert params["after"] == "2024-03-09T23:59:59" and params["before"] == "2024-03-11T00:00:00"


def test_picture_of_another_day_is_never_shown():
    fake = Pictures([article()])
    assert make(fake).get_astronomy_picture_of_day("2026-11-28").startswith("Failed:")


def test_newest_picture_skips_other_articles():
    fake = Pictures([article(link="hubble-about-apod"), article()])
    assert "Nebula" in make(fake).get_astronomy_picture_of_day()


@pytest.mark.parametrize(
    ("media", "video", "image"),
    [
        (
            '<iframe title="t" src="https://www.youtube.com/embed/Ab_1-x?feature=oembed">',
            "https://www.youtube.com/watch?v=Ab_1-x",
            "![A “Bright” Nebula](https://img.youtube.com/vi/Ab_1-x/hqdefault.jpg)",
        ),
        ('<source src="https://assets.science.nasa.gov/a.mp4">', "https://assets.science.nasa.gov/a.mp4", ""),
    ],
)
def test_picture_that_is_a_video(media, video, image):
    text = make(Pictures([article(media)])).get_astronomy_picture_of_day()
    assert f"Video: {video}" in text and image in text and ("![" in text) == bool(image)


@pytest.mark.parametrize(
    "media",
    ["", '<img src="https://evil.example/a.jpg">', '<img src="https://assets.science.nasa.gov/a) ![x](y">', "<iframe>"],
)
def test_unknown_media_falls_back_to_the_api(media):
    assert "apod.nasa.gov/image/nebula.jpg" in make(Pictures([article(media)], PICTURE)).get_astronomy_picture_of_day()


@pytest.mark.parametrize("status", [403, 429, 500])
def test_api_is_used_when_the_site_fails(status):
    fake = Pictures(api=PICTURE, site_status=status)
    text = make(fake).get_astronomy_picture_of_day("yesterday")
    assert "![A Bright Nebula](https://apod.nasa.gov/image/nebula.jpg)" in text and "Copyright: Someone" in text
    assert fake.requests[-1].url.params["date"] == "2026-11-28"


def test_api_placeholder_is_refused():
    logo = {**PICTURE, "url": "https://science.nasa.gov/wp-content/themes/nasa-child/assets/images/nasa-logo@2x.png"}
    text = make(Pictures(api=logo)).get_astronomy_picture_of_day()
    assert "placeholder" in text and "dust" not in text


def test_random_pictures(monkeypatch):
    from nasa_mcp import pictures

    monkeypatch.setattr(pictures.random, "randrange", lambda n: 0)
    fake = Pictures([article(link="apod-1995-june-16-earth", day="1995-06-16T00:00:00")])
    assert make(fake).get_astronomy_picture_of_day(count=2).count("![") == 2


def test_random_pictures_from_the_api():
    fake = Pictures(api=[PICTURE, PICTURE])
    assert make(fake).get_astronomy_picture_of_day(count=2).count("![") == 2
    assert fake.requests[-1].url.params["count"] == "2"


@pytest.mark.parametrize(
    "args",
    [{"date": d} for d in ("1990-01-01", "2030-01-01", "29/11/2026", "x")]
    + [{"count": 6}, {"count": -1}, {"date": "2020-01-01", "count": 1}],
)
def test_picture_bad_input(args):
    fake = Fake(PICTURE)
    assert make(fake).get_astronomy_picture_of_day(**args).startswith("Failed:")
    assert not fake.requests


# --- asteroids ---


def test_asteroids_closest_first():
    many = [asteroid(f"far {i}", str(9_000_000 + i)) for i in range(11)]
    feed = {"near_earth_objects": {"2026-11-29": many, "2026-11-30": [asteroid("near", "50", True)]}}
    fake = Fake(feed)
    lines = make(fake).get_asteroids_feed("", "2026-11-30").splitlines()
    assert lines[0].startswith("12 asteroids") and "1 classed" in lines[0]
    assert "near" in lines[2] and "about 10 to 23 m wide" in lines[2] and "50 km from Earth" in lines[2]
    assert sum(line.startswith("- ") for line in lines) == 10
    assert dict(fake.requests[0].url.params) == {"start_date": "2026-11-29", "end_date": "2026-11-30"}


def test_no_asteroids():
    assert "no asteroids" in make(Fake({"near_earth_objects": {}})).get_asteroids_feed()


@pytest.mark.parametrize("dates", [("2026-11-01", "2026-11-09"), ("2026-11-02", "2026-11-01"), ("x", "")])
def test_asteroids_bad_dates(dates):
    fake = Fake({})
    assert make(fake).get_asteroids_feed(*dates).startswith("Failed:") and not fake.requests


def test_asteroid_number_becomes_nasa_id():
    fake = Fake(asteroid("99942 Apophis", day="2029-04-13"))
    text = make(fake).get_asteroid_lookup("99942")
    assert fake.requests[0].url.path == "/neo/rest/v1/neo/2099942"
    assert "Apophis" in text and "2029-04-13" in text and "every 324 days" in text


def test_only_future_passes_by_earth():
    assert "No future pass" in make(Fake(asteroid(day="2020-01-01"))).get_asteroid_lookup("3000001")
    assert "No future pass" in make(Fake(asteroid(day="2029-01-01", body="Venus"))).get_asteroid_lookup("3000001")


@pytest.mark.parametrize("text", ["", "../feed", "1?x=1", "Apophis", "1234567890", "٣"])
def test_asteroid_id_cannot_change_the_request(text):
    fake = Fake(asteroid())
    assert make(fake).get_asteroid_lookup(text).startswith("Failed:") and not fake.requests


def test_browse():
    page = {"page": {"total_elements": 63172, "total_pages": 6318}, "near_earth_objects": [asteroid("1981 Midas")]}
    text = make(Fake(page)).browse_asteroids(3)
    assert "63172" in text and "Page 3 of 6317" in text and "1981 Midas" in text
    assert make(Fake(page)).browse_asteroids(-1).startswith("Failed:")


# --- space weather ---


@pytest.mark.parametrize(("path", "name"), list(WEATHER.items()))
def test_space_weather(path, name):
    fake = Fake([])
    assert "lists no" in getattr(make(fake), name)()
    assert fake.requests[0].url.path == f"/DONKI/{path}"
    assert fake.requests[0].url.params["startDate"] == "2026-11-22"
    assert ": 1" in getattr(make(Fake([{}])), name)()
    assert set(WEATHER) == set(DONKI)


def test_storm():
    storm = {"startTime": "2026-11-28T18:00Z", "allKpIndex": [{"kpIndex": 5.0}, {"kpIndex": 6.67}]}
    assert "highest Kp index 6.67 of 9" in make(Fake([storm])).get_geomagnetic_storm()


def test_flare():
    flare = {"beginTime": "2026-11-28T18:00Z", "classType": "M2.4", "sourceLocation": "S20W100"}
    assert "class M2.4, S20W100" in make(Fake([flare])).get_solar_flare()


@pytest.mark.parametrize(
    ("runs", "text"),
    [
        ([{"isEarthGB": True, "estimatedShockArrivalTime": "2026-12-01T08:00Z"}], "may reach Earth around 2026-12-01"),
        ([{"isEarthGB": False}], "not expected to reach Earth"),
    ],
)
def test_mass_ejection(runs, text):
    event = {"startTime": "2026-11-28", "cmeAnalyses": [{"isMostAccurate": True, "speed": 827.0, "enlilList": runs}]}
    result = make(Fake([event])).get_coronal_mass_ejection()
    assert "827 km/s" in result and text in result


def test_mass_ejection_without_a_model_says_nothing_about_earth():
    event = {"startTime": "2026-11-28", "cmeAnalyses": [{"isMostAccurate": True, "speed": 500, "enlilList": []}]}
    assert "Earth" not in make(Fake([event])).get_coronal_mass_ejection()


@pytest.mark.parametrize("mark", ["## Summary:", "# Summary:", "## Message Summary:"])
def test_notification_summary(mark):
    item = {
        "messageIssueTime": "2026-11-28",
        "messageType": "CME",
        "messageBody": f"## Head\n{mark}\n\nBig one.\n## Notes:\nno",
    }
    fake = Fake([item])
    assert "CME, Big one.\n" in make(fake).get_notifications(notification_type="CME")
    assert fake.requests[0].url.params["type"] == "CME"


def test_newest_first_and_limited():
    items = [{"eventTime": f"2026-11-{d:02}"} for d in range(1, 14)]
    lines = make(Fake(items)).get_high_speed_stream().splitlines()
    assert lines[1].startswith("- 2026-11-13") and "(3 older ones not shown)" in lines


@pytest.mark.parametrize("dates", [("2026-01-01", "2026-11-01"), ("2026-11-02", "2026-11-01"), ("x", ""), ("", "x")])
def test_space_weather_bad_dates(dates):
    fake = Fake([])
    assert make(fake).get_solar_flare(*dates).startswith("Failed:") and not fake.requests


# --- Landsat ---


def granules(*items):
    entries = [{"time_start": f"{d}T09:00:00Z", "cloud_cover": c, "producer_granule_id": f"id-{d}"} for d, c in items]
    return {"feed": {"entry": entries}}


def test_landsat_newest_up_to_a_date():
    fake = Fake(granules(("2024-07-09", "60"), ("2024-07-01", "0")))
    text = make(fake).get_earth_imagery(37.98, 23.73, "2024-07-10", 0.1)
    assert "taken on 2024-07-09, 60% clouds" in text
    assert "TIME=2024-07-09&BBOX=37.9300,23.6800,38.0300,23.7800)" in text
    assert fake.requests[0].url.params["point"] == "23.7300,37.9800"


def test_landsat_clearest_without_a_date():
    text = make(Fake(granules(("2026-11-21", "60"), ("2026-11-05", "2")))).get_earth_imagery(37.98, 23.73)
    assert "taken on 2026-11-05, 2% clouds" in text


def test_landsat_dates_closest_first():
    fake = Fake(granules(("2024-07-30", "1"), ("2024-07-11", None)))
    lines = make(fake).get_earth_assets(1, 2, "2024-07-10").splitlines()
    assert lines[1] == "- 2024-07-11, id-2024-07-11" and "1% clouds" in lines[2]


@pytest.mark.parametrize(
    "args", [(91, 0), (0, 181), (float("nan"), 0), (0, 0, "1999-01-01"), (0, 0, "", 5), (0, 0, "", 0)]
)
def test_landsat_bad_input(args):
    fake = Fake(granules())
    assert make(fake).get_earth_imagery(*args).startswith("Failed:") and not fake.requests


def test_landsat_nothing_found():
    assert make(Fake(granules())).get_earth_imagery(0, 0).startswith("Failed:")
    assert "no Landsat" in make(Fake(granules())).get_earth_assets(0, 0)


# --- EPIC ---


def test_epic():
    item = {"date": "2026-11-26 10:51:44", "image": "epic_1b_1", "centroid_coordinates": {"lat": -19.8, "lon": 5.6}}
    fake = Fake([item])
    text = make(fake).get_epic_imagery()
    assert "(https://epic.gsfc.nasa.gov/archive/natural/2026/11/26/jpg/epic_1b_1.jpg)" in text
    assert "latitude -19.8, longitude 5.6" in text and fake.requests[0].url.path == "/EPIC/api/natural"


def test_epic_by_date():
    fake = Fake([])
    assert "get_epic_dates" in make(fake).get_epic_imagery_by_date("2026-11-20", "enhanced")
    assert fake.requests[0].url.path == "/EPIC/api/enhanced/date/2026-11-20"


def test_epic_dates():
    text = make(Fake([{"date": "2026-11-26"}, {"date": "2015-06-13"}])).get_epic_dates()
    assert text.startswith("2 days") and "from 2015-06-13 to 2026-11-26" in text


def test_epic_bad_input():
    for name in ("get_epic_imagery", "get_epic_dates"):
        assert getattr(make(Fake([])), name)(collection="../x").startswith("Failed:")
    assert make(Fake([{"date": "2026-11-26 10:51:44", "image": "../x"}])).get_epic_imagery().startswith("Failed:")


# --- exoplanets ---


def test_exoplanet():
    row = {
        "pl_name": "Kepler-22 b",
        "hostname": "Kepler-22",
        "disc_year": 2011,
        "pl_rade": 2.1,
        "pl_eqt": 279.0,
        "sy_dist": 194.6,
    }
    fake = Fake([row])
    text = make(fake).get_exoplanet_data("pl_name = 'Kepler-22 b'")
    assert "found in 2011" in text and "2.10 times Earth's radius" in text and "about 6°C" in text
    assert "635 light years" in text and "mass" not in text
    assert "where pl_name = 'Kepler-22 b' order by" in fake.requests[0].url.params["query"]


def test_exoplanet_tables():
    fake = Fake([{"kepoi_name": "K1", "koi_prad": 1.5, "koi_teq": None}])
    assert "kepoi_name K1, koi_prad 1.5" in make(fake).get_exoplanet_data(table="koi")
    assert " from cumulative order by" in fake.requests[0].url.params["query"]
    assert make(Fake([])).get_exoplanet_data(table="users").startswith("Failed:")


def test_exoplanet_many():
    text = make(Fake([{"pl_name": f"P{i}"} for i in range(11)])).get_exoplanet_data()
    assert "first 10" in text and "P9" in text and "P10" not in text


def test_exoplanet_rejected_query_names_the_columns():
    assert "pl_rade" in make(Fake("<xml>", 400)).get_exoplanet_data("nosuch > 1")


@pytest.mark.parametrize("query", ["a;b", "a -- b", "a /* b", "name = 'x", 'a"b', "a\\b", "x" * 201, "Αθήνα"])
def test_exoplanet_query_limits(query):
    fake = Fake([])
    assert make(fake).get_exoplanet_data(query).startswith("Failed:") and not fake.requests


# --- Mars ---


def curiosity(*photos, total=None):
    items = [
        {"sol": s, "date_taken": t, "instrument": "MAST_LEFT", "https_url": u or f"https://mars.nasa.gov/raw/{s}.jpg"}
        for s, t, u in photos
    ]
    return {"total": len(items) if total is None else total, "items": items}


def perseverance(*photos, total=None):
    images = [
        {
            "sol": s,
            "date_taken_utc": t,
            "camera": {"instrument": "NAVCAM_LEFT"},
            "image_files": {"medium": f"https://mars.nasa.gov/m20/{s}.jpg"},
        }
        for s, t in photos
    ]
    return {"total_results": len(images) if total is None else total, "images": images, "latest_sol": 2032}


def test_curiosity_by_sol_and_camera():
    fake = Fake(curiosity((1000, "2015-05-30T19:07:43", None)))
    text = make(fake).get_mars_rover_photos("curiosity", sol=1000, camera="mast")
    assert "![Curiosity sol 1000](https://mars.nasa.gov/raw/1000.jpg)" in text
    params = fake.requests[0].url.params
    assert params["condition_2"] == "1000:sol:gte" and params["condition_3"] == "1000:sol:lte"
    assert params["condition_4"] == "MAST_LEFT,MAST_RIGHT:instrument:in"


def test_perseverance_camera():
    fake = Fake(perseverance((105, "2021-06-06T18:00:00")))
    assert "sol 105" in make(fake).get_mars_rover_photos("perseverance", sol=105, camera="NAVCAM")
    assert fake.requests[0].url.params["search"] == "NAVCAM_LEFT|NAVCAM_RIGHT"


@pytest.mark.parametrize(
    ("rover", "day", "sols"),
    [("curiosity", "2023-11-07", {"4000", "4001"}), ("perseverance", "2021-06-03", {"101", "102"})],
)
def test_photos_by_date_search_the_right_sols(rover, day, sols):
    fake = Fake(curiosity((4000, f"{day}T01:00", None), (4001, "2023-11-09T01:00", None)))
    if rover == "perseverance":
        fake = Fake(perseverance((101, f"{day}T01:00"), (102, "2021-06-05T01:00")))
    text = make(fake).get_mars_rover_photos(rover, earth_date=day)
    params = fake.requests[0].url.params
    found = {params["condition_2"].split(":")[0], params["condition_3"].split(":")[0]}
    assert sols & found
    assert f"on {day}, 1 in all" in text and text.count("![") == 1


def test_photos_by_date_read_every_batch():
    class Batches(Fake):
        def __call__(self, request):
            page = int(request.url.params["page"])
            self.data = curiosity((4000, f"2023-11-0{7 if page else 8}T01:00", None), total=1500)
            return super().__call__(request)

    fake = Batches()
    assert "1 in all" in make(fake).get_mars_rover_photos("curiosity", earth_date="2023-11-07")
    assert len(fake.requests) == 2


def test_photos_by_date_never_claim_none_after_a_partial_search():
    fake = Fake(curiosity((4000, "2023-11-08T01:00", None), total=999_999))
    assert make(fake).get_mars_rover_photos("curiosity", earth_date="2023-11-07").startswith("Failed:")


def test_newest_photos():
    assert "newest first" in make(Fake(curiosity((5088, "2026-11-28T23:05", None)))).get_mars_rover_photos("curiosity")
    fake = Fake(perseverance((2032, "2026-11-07T11:12")))
    assert "newest first" in make(fake).get_mars_rover_photos("perseverance")
    assert fake.requests[1].url.params["condition_2"] == "2022:sol:gte"


def test_photo_urls_of_other_sites_are_dropped():
    bad = [
        (1, "2012-08-07", u)
        for u in ("http://mars.nasa.gov/a.jpg", "https://evil.example/a.jpg", "https://mars.nasa.gov/a) ![x](y")
    ]
    assert "No Curiosity photos" in make(Fake(curiosity(*bad))).get_mars_rover_photos("curiosity", sol=1)


@pytest.mark.parametrize("rover", ["opportunity", "spirit"])
def test_old_rovers_use_the_library_and_say_so(rover):
    item = {"data": [{"title": "Rock"}], "links": [{"href": "https://images-assets.nasa.gov/image/a~thumb.jpg"}]}
    fake = Fake({"collection": {"items": [item]}})
    text = make(fake).get_mars_rover_photos(rover, sol=10)
    assert "no longer serves" in text and "![Rock](https://images-assets.nasa.gov/image/a~thumb.jpg)" in text
    assert fake.requests[0].url.host == "images-api.nasa.gov"


@pytest.mark.parametrize(
    "args",
    [
        {"rover_name": "x"},
        {"rover_name": "curiosity", "sol": 1, "earth_date": "2020-01-01"},
        {"rover_name": "curiosity", "sol": -1},
        {"rover_name": "curiosity", "page": 0},
        {"rover_name": "curiosity", "camera": "PANCAM"},
        {"rover_name": "perseverance", "earth_date": "2019-01-01"},
    ],
)
def test_mars_bad_input(args):
    fake = Fake({})
    assert make(fake).get_mars_rover_photos(**args).startswith("Failed:") and not fake.requests


def test_manifest():
    text = make(Fake(curiosity((5088, "2026-11-28T23:05", None)))).get_mars_rover_manifest("Curiosity")
    assert "landed on Mars 2012-08-06" in text and "Newest photo: sol 5088, 2026-11-28" in text
    assert text.count("- sol ") == 5
    fake = Fake({})
    assert "Mission ended" in make(fake).get_mars_rover_manifest("spirit") and not fake.requests


def test_every_rover_has_a_mission():
    assert set(MISSIONS) == {"curiosity", "perseverance", "opportunity", "spirit"}

"""What the tools do, independent of MCP. Values that are missing are left out, never guessed."""

from __future__ import annotations

import logging
import random
import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any, Literal

from nasa_mcp.apod import is_picture_of, read_article
from nasa_mcp.client import (
    CURIOSITY_URL,
    EXOPLANET_URL,
    LANDSAT_URL,
    LIBRARY_URL,
    PERSEVERANCE_URL,
    PICTURE_URL,
    NasaClient,
    NasaError,
)

log = logging.getLogger("nasa_mcp.tools")

Collection = Literal["natural", "enhanced"]
Rover = Literal["curiosity", "perseverance", "opportunity", "spirit"]
Table = Literal["exoplanets", "cumulative", "koi", "tce"]
Notification = Literal["all", "FLR", "SEP", "CME", "IPS", "MPC", "GST", "RBE", "report"]

# path of NASA's DONKI service -> (name of the events, name of the time field)
DONKI = {
    "notifications": ("notifications", "messageIssueTime"),
    "FLR": ("solar flares", "beginTime"),
    "CME": ("coronal mass ejections", "startTime"),
    "GST": ("geomagnetic storms", "startTime"),
    "SEP": ("solar energetic particle events", "eventTime"),
    "MPC": ("magnetopause crossings", "eventTime"),
    "RBE": ("radiation belt enhancements", "eventTime"),
    "HSS": ("high speed streams", "eventTime"),
    "WSAEnlilSimulations": ("solar wind simulations", "modelCompletionTime"),
}

MAX_ITEMS = 10
MAX_TEXT = 1200
MAX_WEATHER_DAYS = 60
FIRST_PICTURE = date(1995, 6, 16)
FIRST_EARTH_PHOTO = date(2015, 6, 13)
FIRST_LANDSAT = date(2013, 4, 11)
PHOTOS_PER_PAGE = 10
_QUERY = re.compile(r"[A-Za-z0-9_ .,<>=!'%()+*/\-]{1,200}")


@dataclass(frozen=True)
class Mission:
    launch: str
    landing: date
    # Start of sol 0 at the landing site, UTC.
    sol_zero: datetime
    # Cameras as NASA's raw image service names them. Empty: that service does not have this rover.
    cameras: dict[str, tuple[str, ...]]
    ended: str = ""


def _both(name: str) -> tuple[str, ...]:
    return tuple(f"{name}_{side}_{computer}" for side in ("LEFT", "RIGHT") for computer in "AB")


MISSIONS = {
    "curiosity": Mission(
        "2011-11-26",
        date(2012, 8, 6),
        datetime(2012, 8, 5, 13, 50, tzinfo=UTC),
        {
            "FHAZ": _both("FHAZ"),
            "RHAZ": _both("RHAZ"),
            "MAST": ("MAST_LEFT", "MAST_RIGHT"),
            "CHEMCAM": ("CHEMCAM_RMI",),
            "MAHLI": ("MAHLI",),
            "MARDI": ("MARDI",),
            "NAVCAM": _both("NAV"),
        },
    ),
    "perseverance": Mission(
        "2020-07-30",
        date(2021, 2, 18),
        datetime(2021, 2, 18, 4, 40, tzinfo=UTC),
        {
            "FHAZ": ("FRONT_HAZCAM_LEFT_A", "FRONT_HAZCAM_RIGHT_A"),
            "RHAZ": ("REAR_HAZCAM_LEFT", "REAR_HAZCAM_RIGHT"),
            "MAST": ("MCZ_LEFT", "MCZ_RIGHT"),
            "NAVCAM": ("NAVCAM_LEFT", "NAVCAM_RIGHT"),
            "SUPERCAM": ("SUPERCAM_RMI",),
            "WATSON": ("SHERLOC_WATSON",),
        },
    ),
    "opportunity": Mission(
        "2003-07-08", date(2004, 1, 25), datetime(2004, 1, 24, tzinfo=UTC), {}, "last contact 2018-06-10"
    ),
    "spirit": Mission("2003-06-10", date(2004, 1, 4), datetime(2004, 1, 3, tzinfo=UTC), {}, "last contact 2010-03-22"),
}
SOL_IN_DAYS = 88775.244 / 86400
# The services send at most 100 (Perseverance) photos per request.
BATCH = 100
MAX_BATCHES = 12


def _today() -> date:
    return datetime.now(UTC).date()


def _number(value: Any, text: str, digits: int = 0) -> str | None:
    """Format a number into text, or None when there is no value. NASA sends some numbers as text."""
    try:
        return text.format(f"{float(value):,.{digits}f}")
    except (TypeError, ValueError):
        return None


def _join(*parts: str | None) -> str:
    return ", ".join(p for p in parts if p)


def _dicts(value: Any) -> list[dict]:
    return [x for x in value if isinstance(x, dict)] if isinstance(value, list) else []


def _size(asteroid: dict) -> str | None:
    meters = (asteroid.get("estimated_diameter") or {}).get("meters") or {}
    low = _number(meters.get("estimated_diameter_min"), "{}")
    high = _number(meters.get("estimated_diameter_max"), "{}")
    return f"about {low} to {high} m wide" if low and high else None


def _hazard(asteroid: dict) -> str | None:
    hazard = asteroid.get("is_potentially_hazardous_asteroid")
    if hazard is None:
        return None
    return "classed as potentially hazardous" if hazard else "not classed as hazardous"


def _approach(item: dict) -> str:
    miss, speed = item.get("miss_distance") or {}, item.get("relative_velocity") or {}
    return _join(
        item.get("close_approach_date_full") or item.get("close_approach_date"),
        _number(miss.get("kilometers"), "{} km from " + str(item.get("orbiting_body") or "Earth")),
        _number(miss.get("lunar"), "{} times the distance to the Moon", 1),
        _number(speed.get("kilometers_per_hour"), "{} km/h"),
    )


def _miss(asteroid: dict) -> float:
    try:
        return float(asteroid["close_approach_data"][0]["miss_distance"]["kilometers"])
    except (KeyError, IndexError, TypeError, ValueError):
        return float("inf")


def _plain(text: Any) -> str:
    return " ".join(str(text or "").split())


def _cut(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit].rsplit(" ", 1)[0] + "…"


def _space_weather_details(kind: str, item: dict) -> str | None:
    if kind == "notifications":
        body = str(item.get("messageBody") or "")
        # The summary is the part meant for people; the rest is headers and model settings.
        summary = re.split(r"#\s*(?:Message )?Summary:", body, maxsplit=1)[-1]
        summary = re.split(r"\n\s*##", summary.strip(), maxsplit=1)[0]
        return _join(
            _plain(item.get("messageType")), _cut(_plain(summary), 1500 if item.get("messageType") == "Report" else 300)
        )
    if kind == "FLR":
        return _join(_plain(item.get("classType")) and f"class {item['classType']}", _plain(item.get("sourceLocation")))
    if kind == "CME":
        analyses = _dicts(item.get("cmeAnalyses"))
        best = next((a for a in analyses if a.get("isMostAccurate")), {})
        runs = _dicts(best.get("enlilList"))
        hits = [r for r in runs if r.get("isEarthGB") or r.get("isEarthMinorImpact")]
        arrival = next((r["estimatedShockArrivalTime"] for r in hits if r.get("estimatedShockArrivalTime")), None)
        earth = None
        if hits:
            earth = "model: may reach Earth" + (f" around {arrival}" if arrival else "")
        elif runs:
            earth = "model: not expected to reach Earth"
        return _join(_number(best.get("speed"), "{} km/s"), earth)
    if kind == "GST":
        levels = [k["kpIndex"] for k in _dicts(item.get("allKpIndex")) if isinstance(k.get("kpIndex"), (int, float))]
        return f"highest Kp index {max(levels):g} of 9" if levels else None
    if kind == "WSAEnlilSimulations":
        earth = [
            "reaches Earth" if item.get("isEarthGB") else None,
            "glancing blow to Earth" if item.get("isEarthMinorImpact") else None,
            _plain(item.get("estimatedShockArrivalTime")) and f"arrival {item['estimatedShockArrivalTime']}",
        ]
        return _join(*earth) or "no impact on Earth expected"
    return _join(*(i.get("displayName") for i in _dicts(item.get("instruments"))[:3]))


def _credit(item: dict) -> str | None:
    credit = str(item.get("credit") or "")
    if not credit:
        return None
    # Many already begin with "Image Credit & Copyright:".
    return credit if "Credit" in credit.split(":")[0] else f"Credit: {credit}"


def _picture(item: dict, limit: int) -> str:
    url = str(item.get("url") or "")
    # NASA's service sometimes answers every date with its own logo and an unrelated text.
    if not url.startswith("https://") or "/themes/" in url:
        raise NasaError("NASA's picture service is returning a placeholder instead of the picture right now.")
    video = item.get("media_type") == "video"
    image = item.get("thumbnail_url") if video else url
    alt = re.sub(r"[\[\]]", "", _plain(item["title"]))
    lines = [
        f"{item['title']} ({item['date']})",
        f"Show it with this markdown: ![{alt}]({image})" if image else None,
        f"Video: {url}" if video else None,
        f"Copyright: {_plain(item['copyright'])}" if item.get("copyright") else None,
        _credit(item),
        _cut(_plain(item.get("explanation")), limit),
    ]
    return "\n".join(line for line in lines if line)


def _taken(granule: dict) -> date:
    return date.fromisoformat(str(granule["time_start"])[:10])


def _cloud_percent(granule: dict) -> float:
    try:
        return float(granule["cloud_cover"])
    except (KeyError, TypeError, ValueError):
        return 101


def _cloud(granule: dict) -> str | None:
    percent = _cloud_percent(granule)
    return f"{percent:.0f}% clouds" if percent <= 100 else None


def _check_collection(collection: str) -> None:
    if collection not in ("natural", "enhanced"):
        raise NasaError("collection must be natural or enhanced.")


def _mission(rover_name: str) -> tuple[str, Mission]:
    rover = rover_name.strip().lower()
    if rover not in MISSIONS:
        raise NasaError(f"Unknown rover. Use one of: {', '.join(MISSIONS)}.")
    return rover, MISSIONS[rover]


def _mars_url(url: str) -> bool:
    return bool(re.fullmatch(r"https://mars(?:\.jpl)?\.nasa\.gov/[A-Za-z0-9_./-]+", url))


# table -> (name in the archive, columns, order)
_TABLES = {
    "exoplanets": (
        "pscomppars",
        "pl_name,hostname,disc_year,discoverymethod,pl_orbper,pl_rade,pl_bmasse,pl_eqt,sy_dist",
        "pl_name",
    ),
    "cumulative": (
        "cumulative",
        "kepoi_name,kepler_name,koi_disposition,koi_period,koi_prad,koi_teq,koi_steff",
        "kepoi_name",
    ),
    "tce": ("q1_q17_dr25_tce", "kepid,tce_plnt_num,tce_period,tce_prad,tce_depth", "kepid"),
}
_TABLES["koi"] = _TABLES["cumulative"]


def _planet(row: dict) -> str:
    kelvin = row.get("pl_eqt")
    distance = row.get("sy_dist")
    text = _join(
        f"star {row['hostname']}" if row.get("hostname") else None,
        f"found in {row['disc_year']}" if row.get("disc_year") else None,
        f"by {str(row['discoverymethod']).lower()}" if row.get("discoverymethod") else None,
        _number(row.get("pl_rade"), "{} times Earth's radius", 2),
        _number(row.get("pl_bmasse"), "{} times Earth's mass", 2),
        _number(row.get("pl_orbper"), "year of {} days", 1),
        _number(kelvin - 273.15, "about {}°C") if isinstance(kelvin, (int, float)) else None,
        _number(distance * 3.26156, "{} light years away") if isinstance(distance, (int, float)) else None,
    )
    return f"{row['pl_name']}: {text}"


def _fields(row: dict) -> str:
    return _join(*(f"{key} {value}" for key, value in row.items() if value is not None))


class NasaService:
    def __init__(self, api: NasaClient, today: Callable[[], date] = _today):
        self._api = api
        self._today = today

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

    def _date(self, text: str, earliest: date = date(1900, 1, 1), empty: date | None = None) -> date:
        text = text.strip().lower()
        if text in ("", "today"):
            return empty if empty and not text else self._today()
        if text == "yesterday":
            return self._today() - timedelta(days=1)
        try:
            day = date.fromisoformat(text)
        except ValueError:
            raise NasaError("The date must look like 2026-01-31.") from None
        if day < earliest:
            raise NasaError(f"The date must be {earliest} or later.")
        return day

    # --- Astronomy Picture of the Day ---

    def picture(self, when: str = "", count: int = 0) -> str:
        if count and when.strip():
            raise NasaError("Give a date or a count, not both.")
        if count and not 1 <= count <= 5:
            raise NasaError("count must be 1 to 5.")
        day = None
        if when.strip().lower() not in ("", "today"):
            day = self._date(when, FIRST_PICTURE)
            if day > self._today():
                raise NasaError("There is no picture for a future date.")
        items = self._random_articles(count) if count else self._articles(day)
        limit = MAX_TEXT if len(items) < 2 else 300
        if items:
            texts = [_picture(item, limit) for item in items]
        else:
            texts = [_picture(item, limit) for item in self._picture_api(day, count)]
        return "\n\n".join([*texts, "Source: NASA Astronomy Picture of the Day"])

    def _articles(self, day: date | None) -> list[dict]:
        """The picture of a day, or the newest one. Empty when NASA's site does not have it."""
        params: dict[str, Any] = {"search": "APOD", "orderby": "date", "per_page": 5, "_fields": "date,link,content"}
        if day:
            # Both ends are exclusive, and some pictures are dated exactly midnight.
            params["after"] = f"{day - timedelta(days=1)}T23:59:59"
            params["before"] = f"{day + timedelta(days=1)}T00:00:00"
        try:
            articles = _dicts(self._api.public(PICTURE_URL, params))
            found = (read_article(a) for a in articles if is_picture_of(a, day))
            return [item for item in found if item][:1]
        except (NasaError, AttributeError, TypeError) as exc:
            log.info("no article, trying the API: %s", type(exc).__name__)
            return []

    def _random_articles(self, count: int) -> list[dict]:
        items: list[dict] = []
        days = (self._today() - FIRST_PICTURE).days
        # A few days have no picture.
        for _ in range(count + 3):
            if len(items) < count:
                items += self._articles(FIRST_PICTURE + timedelta(days=random.randrange(days)))
        return items

    def _picture_api(self, day: date | None, count: int) -> list[dict]:
        params: dict[str, Any] = {"thumbs": "true"}
        if count:
            params["count"] = count
        elif day:
            params["date"] = day.isoformat()
        data = self._api.nasa("/planetary/apod", params)
        return data if isinstance(data, list) else [data]

    # --- asteroids ---

    def asteroids_feed(self, start_date: str = "", end_date: str = "") -> str:
        start = self._date(start_date)
        end = self._date(end_date, empty=start)
        if not 0 <= (end - start).days <= 7:
            raise NasaError("end_date must be 0 to 7 days after start_date.")
        data = self._api.nasa("/neo/rest/v1/feed", {"start_date": start.isoformat(), "end_date": end.isoformat()})
        found = [a for group in data["near_earth_objects"].values() for a in _dicts(group)]
        found.sort(key=_miss)
        period = str(start) if start == end else f"{start} to {end}"
        if not found:
            return f"NASA lists no asteroids passing near Earth on {period}."
        hazardous = sum(bool(a.get("is_potentially_hazardous_asteroid")) for a in found)
        lines = [f"{len(found)} asteroids pass near Earth on {period}, {hazardous} classed as potentially hazardous."]
        if len(found) > MAX_ITEMS:
            lines.append(f"The {MAX_ITEMS} closest:")
        for asteroid in found[:MAX_ITEMS]:
            approach = _dicts(asteroid.get("close_approach_data"))
            text = _join(_size(asteroid), _hazard(asteroid), _approach(approach[0]) if approach else None)
            lines.append(f"- {asteroid.get('name')} (id {asteroid.get('id')}): {text}")
        return "\n".join([*lines, "Source: NASA NeoWs"])

    def asteroid(self, asteroid_id: str) -> str:
        number = str(asteroid_id).strip()
        if not re.fullmatch(r"[0-9]{1,9}", number):
            raise NasaError("Give the asteroid's number, e.g. 99942 for Apophis, or the id from the asteroid list.")
        # NASA's id of a numbered asteroid is 2000000 + its number.
        if len(number) <= 6:
            number = str(2_000_000 + int(number))
        data = self._api.nasa(f"/neo/rest/v1/neo/{number}")
        today = self._today().isoformat()
        coming = [
            a
            for a in _dicts(data.get("close_approach_data"))
            if str(a.get("close_approach_date")) >= today and a.get("orbiting_body") == "Earth"
        ]
        orbit = data.get("orbital_data") or {}
        sentry = data.get("is_sentry_object")
        lines = [
            f"{data['name']} (id {data['id']})",
            _join(_size(data), _hazard(data), "on NASA's impact watch list (Sentry)" if sentry else None),
            _join(
                _number(orbit.get("orbital_period"), "Goes around the Sun every {} days"),
                _number(orbit.get("semi_major_axis"), "semi-major axis {} AU", 3),
                _number(orbit.get("eccentricity"), "eccentricity {}", 3),
                _number(orbit.get("inclination"), "inclination {}°", 1),
            ),
            "Next passes by Earth:" if coming else "No future pass by Earth is listed.",
            *(f"- {_approach(a)}" for a in coming[:5]),
            "Source: NASA NeoWs",
        ]
        return "\n".join(line for line in lines if line)

    def browse_asteroids(self, page: int = 0) -> str:
        if not 0 <= page <= 100_000:
            raise NasaError("page must be 0 or more.")
        data = self._api.nasa("/neo/rest/v1/neo/browse", {"page": page, "size": MAX_ITEMS})
        info = data.get("page") or {}
        items = _dicts(data["near_earth_objects"])
        if not items:
            raise NasaError("There is no such page.")
        return "\n".join(
            [
                f"NASA's catalogue has {info.get('total_elements')} near-Earth asteroids."
                f" Page {page} of {int(info.get('total_pages') or 1) - 1}:",
                *(f"- {a.get('name')} (id {a.get('id')}): {_join(_size(a), _hazard(a))}" for a in items),
                "Source: NASA NeoWs",
            ]
        )

    # --- space weather ---

    def space_weather(self, path: str, start_date: str = "", end_date: str = "", kind: str = "") -> str:
        name, time_field = DONKI[path]
        end = self._date(end_date)
        start = self._date(start_date, empty=end - timedelta(days=7))
        if not 0 <= (end - start).days <= MAX_WEATHER_DAYS:
            raise NasaError(f"end_date must be 0 to {MAX_WEATHER_DAYS} days after start_date.")
        params = {"startDate": start.isoformat(), "endDate": end.isoformat()}
        if path == "notifications":
            params["type"] = kind or "all"
        items = _dicts(self._api.nasa(f"/DONKI/{path}", params))
        period = f"from {start} to {end}"
        if not items:
            return f"NASA lists no {name} {period}. Source: NASA DONKI"
        items.sort(key=lambda i: str(i.get(time_field) or ""), reverse=True)
        lines = [f"{name} {period}: {len(items)}" + (", newest first" if len(items) > 1 else "")]
        for item in items[:MAX_ITEMS]:
            lines.append("- " + _join(_plain(item.get(time_field)), _space_weather_details(path, item)))
        if len(items) > MAX_ITEMS:
            lines.append(f"({len(items) - MAX_ITEMS} older ones not shown)")
        return "\n".join([*lines, "Times are UTC. Source: NASA DONKI"])

    # --- Landsat pictures of a place ---

    def _landsat(self, lat: float, lon: float, start: date, end: date) -> list[dict]:
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise NasaError("lat must be -90 to 90 and lon -180 to 180.")
        data = self._api.public(
            LANDSAT_URL,
            {
                "short_name": "HLSL30",
                "point": f"{lon:.4f},{lat:.4f}",
                "temporal": f"{start}T00:00:00Z,{end}T23:59:59Z",
                "sort_key": "-start_date",
                "page_size": 50,
            },
        )
        return _dicts(data["feed"]["entry"])

    def earth_assets(self, lat: float, lon: float, when: str = "") -> str:
        day = self._date(when, FIRST_LANDSAT)
        items = self._landsat(lat, lon, day - timedelta(days=30), day + timedelta(days=30))
        if not items:
            return f"NASA lists no Landsat pictures of {lat}, {lon} within 30 days of {day}."
        items.sort(key=lambda i: abs((_taken(i) - day).days))
        return "\n".join(
            [
                f"Landsat pictures of {lat}, {lon}, closest to {day} first:",
                *(
                    f"- {_join(str(_taken(i)), _cloud(i), _plain(i.get('producer_granule_id')))}"
                    for i in items[:MAX_ITEMS]
                ),
                "Source: NASA Harmonized Landsat Sentinel-2 (HLSL30)",
            ]
        )

    def earth_imagery(self, lat: float, lon: float, when: str = "", dim: float = 0.1) -> str:
        if not 0.02 <= dim <= 2:
            raise NasaError("dim must be 0.02 to 2 degrees.")
        day = self._date(when, FIRST_LANDSAT)
        items = self._landsat(lat, lon, day - timedelta(days=60), day)
        if not items:
            raise NasaError(f"NASA has no Landsat picture of that place in the 60 days before {day}.")
        if not when.strip():
            # No particular day was asked for: the clearest one is worth more than the newest one.
            items.sort(key=_cloud_percent)
        taken, half = _taken(items[0]), dim / 2
        box = f"{lat - half:.4f},{lon - half:.4f},{lat + half:.4f},{lon + half:.4f}"
        url = (
            "https://wvs.earthdata.nasa.gov/api/v1/snapshot?REQUEST=GetSnapshot&CRS=EPSG:4326&FORMAT=image/jpeg"
            f"&LAYERS=HLS_L30_Nadir_BRDF_Adjusted_Reflectance&WIDTH=768&HEIGHT=768&TIME={taken}&BBOX={box}"
        )
        return "\n".join(
            [
                f"Landsat picture of {lat}, {lon}, taken on {taken}"
                + (f", {_cloud(items[0])}" if _cloud(items[0]) else ""),
                f"Show it with this markdown: ![Landsat {taken}]({url})",
                "Black areas were outside the satellite's path. Source: NASA Worldview",
            ]
        )

    # --- EPIC, the whole Earth ---

    def epic(self, collection: str = "natural", when: str = "") -> str:
        _check_collection(collection)
        path = f"/EPIC/api/{collection}" + (f"/date/{self._date(when, FIRST_EARTH_PHOTO)}" if when.strip() else "")
        items = _dicts(self._api.nasa(path))
        if not items:
            raise NasaError(
                "There are no pictures of Earth for that day. Use get_epic_dates for the days that have some."
            )
        lines = [f"{len(items)} pictures of the whole Earth by NASA's EPIC camera:"]
        for item in items[:MAX_ITEMS]:
            taken = datetime.fromisoformat(str(item["date"]))
            image = str(item["image"])
            if not re.fullmatch(r"[A-Za-z0-9_]+", image):
                raise NasaError("NASA returned an answer in an unexpected form.")
            # The public archive needs no key, unlike the one on api.nasa.gov.
            url = f"https://epic.gsfc.nasa.gov/archive/{collection}/{taken:%Y/%m/%d}/jpg/{image}.jpg"
            center = item.get("centroid_coordinates") or {}
            place = _join(_number(center.get("lat"), "latitude {}", 1), _number(center.get("lon"), "longitude {}", 1))
            lines.append(
                f"- {taken:%Y-%m-%d %H:%M} UTC{f' over {place}' if place else ''}: ![Earth {taken:%Y-%m-%d %H:%M}]({url})"
            )
        return "\n".join([*lines, "Show one or two of them in the answer, with the markdown above."])

    def epic_dates(self, collection: str = "natural") -> str:
        _check_collection(collection)
        days = sorted({str(i.get("date"))[:10] for i in _dicts(self._api.nasa(f"/EPIC/api/{collection}/all"))})
        if not days:
            raise NasaError("NASA returned no dates.")
        return (
            f"{len(days)} days have {collection} pictures, from {days[0]} to {days[-1]}."
            f" The newest: {', '.join(reversed(days[-30:]))}"
        )

    # --- exoplanets ---

    def exoplanets(self, query: str = "", table: str = "exoplanets") -> str:
        if table not in _TABLES:
            raise NasaError(f"Unknown table. Use one of: {', '.join(_TABLES)}.")
        source, columns, order = _TABLES[table]
        query = " ".join(query.split())
        # A read-only public database, but still: one condition, no comments and no other statements.
        if query and (not _QUERY.fullmatch(query) or "--" in query or "/*" in query or query.count("'") % 2):
            raise NasaError("The query must be a condition, e.g. pl_rade < 2 and pl_orbper > 300")
        where = f" where {query}" if query else ""
        try:
            rows = _dicts(
                self._api.public(
                    EXOPLANET_URL,
                    {
                        "query": f"select top {MAX_ITEMS + 1} {columns} from {source}{where} order by {order}",
                        "format": "json",
                    },
                )
            )
        except NasaError as exc:
            if query and str(exc).startswith("NASA could not find"):
                raise NasaError(f"NASA did not accept the query. Columns to use: {columns}") from None
            raise
        if not rows:
            return "Nothing in NASA's Exoplanet Archive matches. Text must match exactly, e.g. hostname = 'TRAPPIST-1'."
        more = len(rows) > MAX_ITEMS
        lines = [f"The first {MAX_ITEMS} of more results:" if more else f"{len(rows)} found:"]
        describe = _planet if source == "pscomppars" else _fields
        lines += [f"- {describe(row)}" for row in rows[:MAX_ITEMS]]
        return "\n".join([*lines, "Source: NASA Exoplanet Archive"])

    # --- Mars rovers ---

    def mars_photos(
        self, rover_name: str, sol: int | None = None, earth_date: str = "", camera: str = "", page: int = 1
    ) -> str:
        rover, mission = _mission(rover_name)
        if sol is not None and earth_date.strip():
            raise NasaError("Give sol or earth_date, not both.")
        if not 1 <= page <= 1000:
            raise NasaError("page must be 1 to 1000.")
        if sol is not None and not 0 <= sol <= 20_000:
            raise NasaError("sol must be 0 or more.")
        if not mission.cameras:
            return self._library_photos(rover, page)
        camera = camera.strip().upper()
        if camera and camera not in mission.cameras:
            raise NasaError(f"{rover.title()} has these cameras: {', '.join(mission.cameras)}.")
        names = mission.cameras.get(camera, ())
        day = self._date(earth_date, mission.landing) if earth_date.strip() else None
        fetch = self._curiosity if rover == "curiosity" else self._perseverance
        if day:
            photos = self._photos_of_day(fetch, mission, day, names)
            total = len(photos)
            photos = photos[(page - 1) * PHOTOS_PER_PAGE : page * PHOTOS_PER_PAGE]
        else:
            sols = (sol, sol) if sol is not None else self._newest_sols(rover)
            total, photos = fetch(*sols, names, page, PHOTOS_PER_PAGE)
        what = f"on {day}" if day else f"of sol {sol}" if sol is not None else "newest first"
        if not photos:
            return f"No {rover.title()} photos {what}" + (f" by {camera}." if camera else ".")
        lines = [f"{rover.title()} photos {what}, {total} in all, page {page}:"]
        for photo_sol, taken, name, url in photos:
            lines.append(f"- sol {photo_sol}, {taken[:16]}, {name}: ![{rover.title()} sol {photo_sol}]({url})")
        return "\n".join([*lines, "Show some of them with the markdown above. Source: NASA Mars raw images"])

    def _photos_of_day(self, fetch: Callable, mission: Mission, day: date, names: tuple[str, ...]) -> list[tuple]:
        # A day on Mars is longer than on Earth, so a date spans two sols that also hold photos of other dates.
        begin = datetime(day.year, day.month, day.day, tzinfo=UTC)
        first, last = (
            max(0, int((moment - mission.sol_zero) / timedelta(days=SOL_IN_DAYS)))
            for moment in (begin, begin + timedelta(days=1))
        )
        found: list[tuple] = []
        for page in range(1, MAX_BATCHES + 1):
            total, photos = fetch(first, last, names, page, BATCH)
            found += [p for p in photos if p[1].startswith(day.isoformat())]
            if page * BATCH >= int(total or 0):
                return found
        raise NasaError("There are too many photos around that date. Ask for one camera or one sol.")

    def _newest_sols(self, rover: str) -> tuple[int, int]:
        if rover == "curiosity":
            return -1, -1
        # Without a range of sols, this service needs 15 seconds.
        latest = self._api.public(
            PERSEVERANCE_URL, {"feed": "raw_images", "category": "mars2020", "feedtype": "json", "latest": "true"}
        )
        newest = int(latest["latest_sol"])
        return max(0, newest - 10), newest

    def _curiosity(self, first: int, last: int, names: tuple[str, ...], page: int, size: int):
        params = {
            "order": "sol desc",
            "per_page": size,
            "page": page - 1,
            "condition_1": "msl:mission",
            "extended": "thumbnail::sample_type::noteq",
        }
        conditions = [f"{first}:sol:gte", f"{last}:sol:lte"] if first >= 0 else []
        if names:
            conditions.append(f"{','.join(names)}:instrument:in")
        params |= {f"condition_{n}": text for n, text in enumerate(conditions, 2)}
        data = self._api.public(CURIOSITY_URL, params)
        photos = [
            (i.get("sol"), str(i.get("date_taken")), _plain(i.get("instrument")), str(i.get("https_url")))
            for i in _dicts(data["items"])
        ]
        return int(data.get("total") or 0), [p for p in photos if _mars_url(p[3])]

    def _perseverance(self, first: int, last: int, names: tuple[str, ...], page: int, size: int):
        params = {
            "feed": "raw_images",
            "category": "mars2020",
            "feedtype": "json",
            "order": "sol desc",
            "num": size,
            "page": page - 1,
            "extended": "sample_type::full",
        }
        if first >= 0:
            params |= {"condition_2": f"{first}:sol:gte", "condition_3": f"{last}:sol:lte"}
        if names:
            params["search"] = "|".join(names)
        data = self._api.public(PERSEVERANCE_URL, params)
        photos = [
            (
                i.get("sol"),
                str(i.get("date_taken_utc")),
                _plain((i.get("camera") or {}).get("instrument")),
                str((i.get("image_files") or {}).get("medium")),
            )
            for i in _dicts(data["images"])
        ]
        return int(data.get("total_results") or 0), [p for p in photos if _mars_url(p[3])]

    def _library_photos(self, rover: str, page: int) -> str:
        data = self._api.public(
            LIBRARY_URL,
            {"q": f"mars exploration rover {rover}", "media_type": "image", "page": page, "page_size": MAX_ITEMS},
        )
        lines = []
        for item in _dicts(data["collection"]["items"]):
            about = (_dicts(item.get("data")) or [{}])[0]
            urls = [str(link.get("href")) for link in _dicts(item.get("links"))]
            url = next((u for u in urls if u.startswith("https://images-assets.nasa.gov/")), "")
            if url:
                alt = re.sub(r"[\[\]]", "", _plain(about.get("title")))
                lines.append(f"- {alt}: ![{alt}]({url.replace(' ', '%20')})")
        if not lines:
            return f"NASA's image library has no more {rover.title()} photos."
        return "\n".join(
            [
                f"NASA no longer serves {rover.title()}'s photos by sol, date or camera."
                " These are from its image library:",
                *lines,
                "Show some of them with the markdown above. Source: NASA Image Library",
            ]
        )

    def mars_manifest(self, rover_name: str) -> str:
        rover, mission = _mission(rover_name)
        lines = [f"{rover.title()}: launched {mission.launch}, landed on Mars {mission.landing}"]
        if not mission.cameras:
            return "\n".join([*lines, f"Mission ended, {mission.ended}"])
        fetch = self._curiosity if rover == "curiosity" else self._perseverance
        _, photos = fetch(*self._newest_sols(rover), (), 1, 1)
        sol, taken = photos[0][0], photos[0][1]
        lines += [
            f"Newest photo: sol {sol}, {taken[:10]}",
            f"Cameras: {', '.join(mission.cameras)}",
            "Photos of the last sols:",
        ]
        for number in range(int(sol), max(-1, int(sol) - 5), -1):
            lines.append(f"- sol {number}: {fetch(number, number, (), 1, 1)[0]}")
        return "\n".join(line for line in lines if line)

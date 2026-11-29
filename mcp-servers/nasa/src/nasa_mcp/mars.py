"""Photos and facts of the Mars rovers."""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Literal

from nasa_mcp.client import CURIOSITY_URL, LIBRARY_URL, PERSEVERANCE_URL, NasaError
from nasa_mcp.common import MAX_ITEMS, Source, dicts, plain

Rover = Literal["curiosity", "perseverance", "opportunity", "spirit"]
PHOTOS_PER_PAGE = 10
SOL_IN_DAYS = 88775.244 / 86400
# The most photos the services send per request.
BATCHES = {"curiosity": 1000, "perseverance": 100}
MAX_BATCHES = 12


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


def _mission(rover_name: str) -> tuple[str, Mission]:
    rover = rover_name.strip().lower()
    if rover not in MISSIONS:
        raise NasaError(f"Unknown rover. Use one of: {', '.join(MISSIONS)}.")
    return rover, MISSIONS[rover]


def _mars_url(url: str) -> bool:
    return bool(re.fullmatch(r"https://mars(?:\.jpl)?\.nasa\.gov/[A-Za-z0-9_./-]+", url))


class Mars(Source):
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
            photos = self._photos_of_day(fetch, mission, day, names, BATCHES[rover])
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

    def _photos_of_day(
        self, fetch: Callable, mission: Mission, day: date, names: tuple[str, ...], batch: int
    ) -> list[tuple]:
        # A day on Mars is longer than on Earth, so a date spans two sols that also hold photos of other dates.
        begin = datetime(day.year, day.month, day.day, tzinfo=UTC)
        first, last = (
            max(0, int((moment - mission.sol_zero) / timedelta(days=SOL_IN_DAYS)))
            for moment in (begin, begin + timedelta(days=1))
        )
        found: list[tuple] = []
        for page in range(1, MAX_BATCHES + 1):
            total, photos = fetch(first, last, names, page, batch)
            found += [p for p in photos if p[1].startswith(day.isoformat())]
            if page * batch >= total:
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
            (i.get("sol"), str(i.get("date_taken")), plain(i.get("instrument")), str(i.get("https_url")))
            for i in dicts(data["items"])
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
                plain((i.get("camera") or {}).get("instrument")),
                str((i.get("image_files") or {}).get("medium")),
            )
            for i in dicts(data["images"])
        ]
        return int(data.get("total_results") or 0), [p for p in photos if _mars_url(p[3])]

    def _library_photos(self, rover: str, page: int) -> str:
        data = self._api.public(
            LIBRARY_URL,
            {"q": f"mars exploration rover {rover}", "media_type": "image", "page": page, "page_size": MAX_ITEMS},
        )
        lines = []
        for item in dicts(data["collection"]["items"]):
            about = (dicts(item.get("data")) or [{}])[0]
            urls = [str(link.get("href")) for link in dicts(item.get("links"))]
            url = next((u for u in urls if u.startswith("https://images-assets.nasa.gov/")), "")
            if url:
                alt = re.sub(r"[\[\]]", "", plain(about.get("title")))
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

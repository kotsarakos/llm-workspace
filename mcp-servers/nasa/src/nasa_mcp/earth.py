"""Pictures of Earth: Landsat for a place, EPIC for the whole planet."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from typing import Literal

from nasa_mcp.client import LANDSAT_URL, NasaError
from nasa_mcp.common import MAX_ITEMS, Source, dicts, join, number, plain

Collection = Literal["natural", "enhanced"]
FIRST_EARTH_PHOTO = date(2015, 6, 13)
FIRST_LANDSAT = date(2013, 4, 11)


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


class Earth(Source):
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
        return dicts(data["feed"]["entry"])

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
                    f"- {join(str(_taken(i)), _cloud(i), plain(i.get('producer_granule_id')))}"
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

    def epic(self, collection: str = "natural", when: str = "") -> str:
        _check_collection(collection)
        path = f"/EPIC/api/{collection}" + (f"/date/{self._date(when, FIRST_EARTH_PHOTO)}" if when.strip() else "")
        items = dicts(self._api.nasa(path))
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
            place = join(number(center.get("lat"), "latitude {}", 1), number(center.get("lon"), "longitude {}", 1))
            lines.append(
                f"- {taken:%Y-%m-%d %H:%M} UTC{f' over {place}' if place else ''}: ![Earth {taken:%Y-%m-%d %H:%M}]({url})"
            )
        return "\n".join([*lines, "Show one or two of them in the answer, with the markdown above."])

    def epic_dates(self, collection: str = "natural") -> str:
        _check_collection(collection)
        days = sorted({str(i.get("date"))[:10] for i in dicts(self._api.nasa(f"/EPIC/api/{collection}/all"))})
        if not days:
            raise NasaError("NASA returned no dates.")
        return (
            f"{len(days)} days have {collection} pictures, from {days[0]} to {days[-1]}."
            f" The newest: {', '.join(reversed(days[-30:]))}"
        )

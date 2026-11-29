"""Asteroids near Earth (NeoWs)."""

from __future__ import annotations

import re

from nasa_mcp.client import NasaError
from nasa_mcp.common import MAX_ITEMS, Source, dicts, join, number


def _size(asteroid: dict) -> str | None:
    meters = (asteroid.get("estimated_diameter") or {}).get("meters") or {}
    low = number(meters.get("estimated_diameter_min"), "{}")
    high = number(meters.get("estimated_diameter_max"), "{}")
    return f"about {low} to {high} m wide" if low and high else None


def _hazard(asteroid: dict) -> str | None:
    hazard = asteroid.get("is_potentially_hazardous_asteroid")
    if hazard is None:
        return None
    return "classed as potentially hazardous" if hazard else "not classed as hazardous"


def _approach(item: dict) -> str:
    miss, speed = item.get("miss_distance") or {}, item.get("relative_velocity") or {}
    return join(
        item.get("close_approach_date_full") or item.get("close_approach_date"),
        number(miss.get("kilometers"), "{} km from " + str(item.get("orbiting_body") or "Earth")),
        number(miss.get("lunar"), "{} times the distance to the Moon", 1),
        number(speed.get("kilometers_per_hour"), "{} km/h"),
    )


def _miss(asteroid: dict) -> float:
    try:
        return float(asteroid["close_approach_data"][0]["miss_distance"]["kilometers"])
    except (KeyError, IndexError, TypeError, ValueError):
        return float("inf")


class Asteroids(Source):
    def asteroids_feed(self, start_date: str = "", end_date: str = "") -> str:
        start = self._date(start_date)
        end = self._date(end_date, empty=start)
        if not 0 <= (end - start).days <= 7:
            raise NasaError("end_date must be 0 to 7 days after start_date.")
        data = self._api.nasa("/neo/rest/v1/feed", {"start_date": start.isoformat(), "end_date": end.isoformat()})
        found = [a for group in data["near_earth_objects"].values() for a in dicts(group)]
        found.sort(key=_miss)
        period = str(start) if start == end else f"{start} to {end}"
        if not found:
            return f"NASA lists no asteroids passing near Earth on {period}."
        hazardous = sum(bool(a.get("is_potentially_hazardous_asteroid")) for a in found)
        lines = [f"{len(found)} asteroids pass near Earth on {period}, {hazardous} classed as potentially hazardous."]
        if len(found) > MAX_ITEMS:
            lines.append(f"The {MAX_ITEMS} closest:")
        for asteroid in found[:MAX_ITEMS]:
            approach = dicts(asteroid.get("close_approach_data"))
            text = join(_size(asteroid), _hazard(asteroid), _approach(approach[0]) if approach else None)
            lines.append(f"- {asteroid.get('name')} (id {asteroid.get('id')}): {text}")
        return "\n".join([*lines, "Source: NASA NeoWs"])

    def asteroid(self, asteroid_id: str) -> str:
        spk_id = str(asteroid_id).strip()
        if not re.fullmatch(r"[0-9]{1,9}", spk_id):
            raise NasaError("Give the asteroid's number, e.g. 99942 for Apophis, or the id from the asteroid list.")
        # NASA's id of a numbered asteroid is 2000000 + its number.
        if len(spk_id) <= 6:
            spk_id = str(2_000_000 + int(spk_id))
        data = self._api.nasa(f"/neo/rest/v1/neo/{spk_id}")
        today = self._today().isoformat()
        coming = [
            a
            for a in dicts(data.get("close_approach_data"))
            if str(a.get("close_approach_date")) >= today and a.get("orbiting_body") == "Earth"
        ]
        orbit = data.get("orbital_data") or {}
        sentry = data.get("is_sentry_object")
        lines = [
            f"{data['name']} (id {data['id']})",
            join(_size(data), _hazard(data), "on NASA's impact watch list (Sentry)" if sentry else None),
            join(
                number(orbit.get("orbital_period"), "Goes around the Sun every {} days"),
                number(orbit.get("semi_major_axis"), "semi-major axis {} AU", 3),
                number(orbit.get("eccentricity"), "eccentricity {}", 3),
                number(orbit.get("inclination"), "inclination {}°", 1),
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
        items = dicts(data["near_earth_objects"])
        if not items:
            raise NasaError("There is no such page.")
        return "\n".join(
            [
                f"NASA's catalogue has {info.get('total_elements')} near-Earth asteroids."
                f" Page {page} of {int(info.get('total_pages') or 1) - 1}:",
                *(f"- {a.get('name')} (id {a.get('id')}): {join(_size(a), _hazard(a))}" for a in items),
                "Source: NASA NeoWs",
            ]
        )

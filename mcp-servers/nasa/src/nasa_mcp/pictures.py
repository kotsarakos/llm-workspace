"""Astronomy Picture of the Day."""

from __future__ import annotations

import logging
import random
import re
from datetime import date, timedelta
from typing import Any

from nasa_mcp.apod import is_picture_of, read_article
from nasa_mcp.client import PICTURE_URL, NasaError
from nasa_mcp.common import Source, cut, dicts, plain

log = logging.getLogger("nasa_mcp.tools")

MAX_TEXT = 1200
FIRST_PICTURE = date(1995, 6, 16)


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
    alt = re.sub(r"[\[\]]", "", plain(item["title"]))
    lines = [
        f"{item['title']} ({item['date']})",
        f"Show it with this markdown: ![{alt}]({image})" if image else None,
        f"Video: {url}" if video else None,
        f"Copyright: {plain(item['copyright'])}" if item.get("copyright") else None,
        _credit(item),
        cut(plain(item.get("explanation")), limit),
    ]
    return "\n".join(line for line in lines if line)


class Pictures(Source):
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
            articles = dicts(self._api.public(PICTURE_URL, params))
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

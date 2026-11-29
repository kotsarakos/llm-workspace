"""Reads the Astronomy Picture of the Day from the articles of science.nasa.gov, where it lives since 2026."""

from __future__ import annotations

import re
from datetime import date
from html import unescape
from typing import Any

# The month names in the links are English, whatever the language of this computer.
_MONTHS = ("january february march april may june july august september october november december").split()
_IMAGE = re.compile(r'<img[^>]*?\ssrc="(https://assets\.science\.nasa\.gov/[A-Za-z0-9_./%~?=&;-]+)"')
_VIDEO = re.compile(r'<source[^>]*?\ssrc="(https://assets\.science\.nasa\.gov/[A-Za-z0-9_./%~-]+)"')
_YOUTUBE = re.compile(r'<iframe[^>]*?\ssrc="https://www\.youtube(?:-nocookie)?\.com/embed/([A-Za-z0-9_-]+)')


# The largest side of a picture, enough for the chat. The originals are several times as heavy.
MAX_SIDE = 1024


def _smaller(url: str) -> str:
    """NASA's image service scales to the w and h in the link, and keeps the proportions."""
    size = re.search(r"\?w=(\d+)&h=(\d+)", url)
    if not size or max(int(size[1]), int(size[2])) <= MAX_SIDE:
        return url
    return url.replace(size[0], f"?w={MAX_SIDE}&h={MAX_SIDE}", 1)


def _text(html: str) -> str:
    text = " ".join(unescape(re.sub(r"<[^>]+>", "", html)).split())
    # Links leave a space before the punctuation that follows them.
    return re.sub(r" +([,.;:!?)])", r"\1", text).replace("( ", "(")


def _find(pattern: str, html: str) -> str:
    match = re.search(pattern, html, re.S)
    return match[1] if match else ""


def is_picture_of(article: dict[str, Any], day: date | None = None) -> bool:
    """Whether the article is a picture of the day, and of this day if one is given."""
    link = str(article.get("link") or "")
    if day is None:
        return "/apod-" in link
    return f"/apod-{day.year}-{_MONTHS[day.month - 1]}-{day.day}-" in link


def read_article(article: dict[str, Any]) -> dict[str, str] | None:
    """The same fields NASA's APOD API has, or None when the article is not built as expected."""
    html = str((article.get("content") or {}).get("rendered") or "")
    media = _find(r"media-detail-hero__media(.*?)media-detail-hero__description", html)
    title = _text(_find(r"<h[12][^>]*>(.*?)</h[12]>", media))
    explanation = _text(_find(r"media-detail-hero__description[^>]*>(.*?)</p>", html))
    explanation = re.sub(r"^Explanation:\s*", "", explanation)
    explanation = re.split(r"\s*Tomorrow.s [Pp]icture", explanation)[0]
    if not title or not explanation:
        return None
    item = {
        "date": str(article.get("date") or "")[:10],
        "title": title,
        "explanation": explanation,
        "credit": re.sub(r"^(?:Image )?Credit:\s*", "", _text(_find(r"Credit:?\s*</th>\s*<td[^>]*>(.*?)</td>", html))),
    }
    if image := _IMAGE.search(media):
        return {**item, "media_type": "image", "url": _smaller(unescape(image[1]))}
    if youtube := _YOUTUBE.search(media):
        return {
            **item,
            "media_type": "video",
            "url": f"https://www.youtube.com/watch?v={youtube[1]}",
            "thumbnail_url": f"https://img.youtube.com/vi/{youtube[1]}/hqdefault.jpg",
        }
    if video := _VIDEO.search(media):
        return {**item, "media_type": "video", "url": video[1]}
    return None

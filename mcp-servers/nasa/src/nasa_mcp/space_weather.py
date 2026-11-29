"""Storms, flares and other space weather (DONKI)."""

from __future__ import annotations

import re
from datetime import timedelta
from typing import Literal

from nasa_mcp.client import NasaError
from nasa_mcp.common import MAX_ITEMS, Source, cut, dicts, join, number, plain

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
MAX_WEATHER_DAYS = 60


def _space_weather_details(kind: str, item: dict) -> str | None:
    if kind == "notifications":
        body = str(item.get("messageBody") or "")
        # The summary is the part meant for people; the rest is headers and model settings.
        summary = re.split(r"#\s*(?:Message )?Summary:", body, maxsplit=1)[-1]
        summary = re.split(r"\n\s*##", summary.strip(), maxsplit=1)[0]
        return join(
            plain(item.get("messageType")), cut(plain(summary), 1500 if item.get("messageType") == "Report" else 300)
        )
    if kind == "FLR":
        return join(plain(item.get("classType")) and f"class {item['classType']}", plain(item.get("sourceLocation")))
    if kind == "CME":
        analyses = dicts(item.get("cmeAnalyses"))
        best = next((a for a in analyses if a.get("isMostAccurate")), {})
        runs = dicts(best.get("enlilList"))
        hits = [r for r in runs if r.get("isEarthGB") or r.get("isEarthMinorImpact")]
        arrival = next((r["estimatedShockArrivalTime"] for r in hits if r.get("estimatedShockArrivalTime")), None)
        earth = None
        if hits:
            earth = "model: may reach Earth" + (f" around {arrival}" if arrival else "")
        elif runs:
            earth = "model: not expected to reach Earth"
        return join(number(best.get("speed"), "{} km/s"), earth)
    if kind == "GST":
        levels = [k["kpIndex"] for k in dicts(item.get("allKpIndex")) if isinstance(k.get("kpIndex"), (int, float))]
        return f"highest Kp index {max(levels):g} of 9" if levels else None
    if kind == "WSAEnlilSimulations":
        earth = [
            "reaches Earth" if item.get("isEarthGB") else None,
            "glancing blow to Earth" if item.get("isEarthMinorImpact") else None,
            plain(item.get("estimatedShockArrivalTime")) and f"arrival {item['estimatedShockArrivalTime']}",
        ]
        return join(*earth) or "no impact on Earth expected"
    return join(*(i.get("displayName") for i in dicts(item.get("instruments"))[:3]))


class SpaceWeather(Source):
    def space_weather(self, path: str, start_date: str = "", end_date: str = "", kind: str = "") -> str:
        name, time_field = DONKI[path]
        end = self._date(end_date)
        start = self._date(start_date, empty=end - timedelta(days=7))
        if not 0 <= (end - start).days <= MAX_WEATHER_DAYS:
            raise NasaError(f"end_date must be 0 to {MAX_WEATHER_DAYS} days after start_date.")
        params = {"startDate": start.isoformat(), "endDate": end.isoformat()}
        if path == "notifications":
            params["type"] = kind or "all"
        items = dicts(self._api.nasa(f"/DONKI/{path}", params))
        period = f"from {start} to {end}"
        if not items:
            return f"NASA lists no {name} {period}. Source: NASA DONKI"
        items.sort(key=lambda i: str(i.get(time_field) or ""), reverse=True)
        lines = [f"{name} {period}: {len(items)}" + (", newest first" if len(items) > 1 else "")]
        for item in items[:MAX_ITEMS]:
            lines.append("- " + join(plain(item.get(time_field)), _space_weather_details(path, item)))
        if len(items) > MAX_ITEMS:
            lines.append(f"({len(items) - MAX_ITEMS} older ones not shown)")
        return "\n".join([*lines, "Times are UTC. Source: NASA DONKI"])

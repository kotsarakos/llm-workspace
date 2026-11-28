"""What the tool does, independent of MCP."""

from __future__ import annotations

import logging
import time
from collections.abc import Callable
from datetime import datetime
from typing import Literal

from file_finder_mcp.match import KINDS, search
from file_finder_mcp.scan import Entry, Scan, ScanError, scan_all

log = logging.getLogger("file_finder_mcp.tools")

Kind = Literal["any", "document", "spreadsheet", "presentation", "image", "video", "audio", "archive", "code", "folder"]
SHOWN = 10
MAX_NAME = 200


def _size(size: int) -> str:
    value, unit = float(size), "B"
    for unit in ("B", "KB", "MB", "GB"):
        if value < 1024 or unit == "GB":
            break
        value /= 1024
    return f"{value:.0f} {unit}" if unit in ("B", "KB") else f"{value:.1f} {unit}"


def describe(entry: Entry) -> str:
    # File names can hold line breaks on Linux: keep each result on one line.
    path = "".join(c if c.isprintable() else "?" for c in entry.path)
    what = "folder" if entry.is_folder else _size(entry.size)
    return f"{path} ({what}, changed {datetime.fromtimestamp(entry.modified):%d %b %Y %H:%M})"


def find_file(
    name: str = "",
    kind: str = "any",
    days: int = 0,
    *,
    scanner: Callable[[], Scan] = scan_all,
    now: Callable[[], float] = time.time,
) -> str:
    try:
        result = _find(name.strip(), kind, days, scanner, now)
    except ScanError as exc:
        result = f"Failed: {exc}"
    # What the user looks for can be personal, so only the outcome is logged.
    log.info("tool=find_file -> %s", "failed" if result.startswith("Failed") else "ok")
    return result


def _find(name: str, kind: str, days: int, scanner: Callable[[], Scan], now: Callable[[], float]) -> str:
    if kind != "any" and kind != "folder" and kind not in KINDS:
        raise ScanError(f"Unknown kind. Use one of: any, folder, {', '.join(KINDS)}.")
    if len(name) > MAX_NAME or days < 0:
        raise ScanError("The name is too long or days is negative.")
    if not name and kind == "any" and not days:
        raise ScanError("Ask the user for part of the name, the type of file, or how recent it is.")
    scan = scanner()
    newer_than = now() - days * 86400 if days else float("-inf")
    found, similar = search(scan.entries, name, kind, newer_than)
    note = "" if scan.complete else "\nThe search stopped early because there are too many files: some may be missing."
    if not found:
        return (
            "Nothing was found. Searched: personal folders and drives, not program folders, "
            "hidden files or cloud files that are not on this computer." + note
        )
    head = "No exact match. Similar names:" if similar else f"Found {len(found)}:"
    if len(found) > SHOWN:
        head = head.replace(":", f", showing the first {SHOWN}:")
    lines = [f"{i}. {describe(e)}" for i, e in enumerate(found[:SHOWN], 1)]
    return "\n".join([head, *lines]) + note

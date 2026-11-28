"""What the tool does, independent of MCP."""

from __future__ import annotations

import logging
from collections.abc import Callable
from typing import Literal

from pc_specs_mcp import linux, windows
from pc_specs_mcp.report import SECTIONS, Rows, render
from pc_specs_mcp.windows import SpecsError

log = logging.getLogger("pc_specs_mcp.tools")

Part = Literal["all", "system", "cpu", "memory", "gpu", "storage", "battery", "display"]


def collect(parts: list[str]) -> Rows:
    # Under WSL ask Windows: Linux there only sees the share of the hardware WSL was given.
    return windows.collect(parts) if windows.find_powershell() else linux.collect(parts)


def get_pc_specs(part: str = "all", collector: Callable[[list[str]], Rows] = collect) -> str:
    if part != "all" and part not in SECTIONS:
        return f"Failed: unknown part '{part}'. Use one of: all, {', '.join(SECTIONS)}."
    parts = list(SECTIONS) if part == "all" else [part]
    try:
        result = render(parts, collector(parts))
    except SpecsError as exc:
        result = f"Failed: {exc}"
    log.info("tool=get_pc_specs part=%s -> %s", part, "failed" if result.startswith("Failed") else "ok")
    return result

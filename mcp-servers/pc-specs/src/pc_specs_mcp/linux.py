"""Read the same data on native Linux, from /proc and /sys. Read-only.

Returns rows in the shape of windows.collect(), so one formatter serves both.
"""

from __future__ import annotations

import os
import platform
import shutil
from pathlib import Path


def _read(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace").strip()
    except OSError:
        return ""


def _number(path: Path) -> int:
    text = _read(path)
    return int(text) if text.isdigit() else 0


def _fields(text: str) -> dict[str, str]:
    pairs = (line.split(":", 1) for line in text.splitlines() if ":" in line)
    return {key.strip(): value.strip() for key, value in pairs}


def _kib(value: str) -> int:
    return int(value.split()[0]) if value else 0


def collect(parts: list[str], root: Path = Path("/")) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    if "system" in parts:
        dmi = root / "sys/class/dmi/id"
        vendor, model = _read(dmi / "sys_vendor"), _read(dmi / "product_name")
        out["system.computer"] = [{"Manufacturer": vendor, "Model": model}] if model else []
        release = dict(line.split("=", 1) for line in _read(root / "etc/os-release").splitlines() if "=" in line)
        uptime = _read(root / "proc/uptime").split(".")[0]
        name = release.get("PRETTY_NAME", "Linux").strip('"')
        out["system.os"] = [
            {
                "Caption": name,
                "OSArchitecture": platform.machine(),
                "UptimeSeconds": int(uptime) if uptime.isdigit() else 0,
            }
        ]
    if "cpu" in parts:
        info = _fields(_read(root / "proc/cpuinfo").split("\n\n")[0])
        cores = info.get("cpu cores", "")
        out["cpu.cpu"] = [
            {
                "Name": info.get("model name", platform.machine()),
                "NumberOfCores": int(cores) if cores.isdigit() else 0,
                "NumberOfLogicalProcessors": os.cpu_count() or 0,
            }
        ]
    if "memory" in parts:
        mem = _fields(_read(root / "proc/meminfo"))
        out["memory.usage"] = [
            {
                "TotalVisibleMemorySize": _kib(mem.get("MemTotal", "")),
                "FreePhysicalMemory": _kib(mem.get("MemAvailable", "")),
            }
        ]
    if "storage" in parts:
        usage = shutil.disk_usage(root)
        out["storage.volumes"] = [{"DeviceID": "/", "Size": usage.total, "FreeSpace": usage.free}]
    if "battery" in parts:
        for bat in sorted((root / "sys/class/power_supply").glob("BAT*")):
            # Only energy_* files are in watt-hours; charge_* (amp-hours) would need the voltage.
            state = _read(bat / "status")
            out.setdefault("battery.battery", []).append({"EstimatedChargeRemaining": _number(bat / "capacity")})
            out.setdefault("battery.status", []).append(
                {"Charging": state == "Charging", "Discharging": state == "Discharging"}
            )
            for key, field, file in (
                ("full", "FullChargedCapacity", "energy_full"),
                ("design", "DesignedCapacity", "energy_full_design"),
                ("cycles", "CycleCount", "cycle_count"),
            ):
                scale = 1 if key == "cycles" else 1000
                out.setdefault(f"battery.{key}", []).append({field: _number(bat / file) // scale})
    return out

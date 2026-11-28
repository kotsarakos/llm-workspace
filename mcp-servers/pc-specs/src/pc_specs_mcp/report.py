"""Turn raw rows into short text for the model. A value that could not be read is left out, never guessed."""

from __future__ import annotations

import math
from collections import Counter

Rows = dict[str, list[dict]]

GIB = 1024**3
_MEMORY_TYPES = {20: "DDR", 21: "DDR2", 24: "DDR3", 26: "DDR4", 29: "LPDDR3", 30: "LPDDR4", 34: "DDR5", 35: "LPDDR5"}
_MEDIA = {3: "HDD", 4: "SSD"}
_BUS = {7: "USB", 8: "RAID", 11: "SATA", 17: "NVMe"}
_HEALTH = {0: "healthy", 1: "warning", 2: "unhealthy"}


def _duration(seconds: int) -> str:
    minutes = seconds // 60
    days, hours, mins = minutes // 1440, minutes // 60 % 24, minutes % 60
    return f"{days} d {hours} h" if days else f"{hours} h {mins} min"


def _names(rows: list[dict], key: str) -> list[str]:
    return list(dict.fromkeys(str(r[key]).strip() for r in rows if r.get(key)))


def system(rows: Rows) -> list[str]:
    out = []
    for r in rows.get("system.computer", []):
        maker, model = (r.get("Manufacturer") or "").strip(), (r.get("Model") or "").strip()
        # Some makers repeat the model: "Laptop 14 AB12_AB12".
        if "_" in model and model.split("_")[0].endswith(model.split("_")[-1]):
            model = model.rsplit("_", 1)[0]
        out.append(f"Computer: {maker} {model}".rstrip())
    for r in rows.get("system.os", []):
        build = f", build {r['BuildNumber']}" if r.get("BuildNumber") else ""
        out.append(f"Operating system: {r.get('Caption')} ({r.get('OSArchitecture')}{build})")
        if r.get("UptimeSeconds"):
            out.append(f"Time since the last restart: {_duration(int(r['UptimeSeconds']))}")
    out += [f"BIOS version: {name}" for name in _names(rows.get("system.bios", []), "SMBIOSBIOSVersion")]
    return out


def cpu(rows: Rows) -> list[str]:
    out = []
    for r in rows.get("cpu.cpu", []):
        text = f"Processor: {str(r.get('Name')).strip()}"
        if r.get("NumberOfCores"):
            text += f", {r['NumberOfCores']} cores"
        if r.get("NumberOfLogicalProcessors"):
            text += f", {r['NumberOfLogicalProcessors']} threads"
        if r.get("MaxClockSpeed"):
            text += f", base clock {r['MaxClockSpeed'] / 1000:.1f} GHz"
        if r.get("LoadPercentage") is not None:
            text += f", load now {r['LoadPercentage']}%"
        out.append(text)
    return out + [f"AI processor (NPU): {name}" for name in _names(rows.get("cpu.npu", []), "Name")]


def memory(rows: Rows) -> list[str]:
    out = []
    modules = [m for m in rows.get("memory.modules", []) if m.get("Capacity")]
    if modules:
        text = f"RAM installed: {sum(int(m['Capacity']) for m in modules) / GIB:.0f} GB"
        kinds = Counter(_MEMORY_TYPES.get(m.get("SMBIOSMemoryType")) for m in modules)
        kind, speeds = kinds.most_common(1)[0][0], _names(modules, "ConfiguredClockSpeed")
        if kind:
            text += f" {kind}"
        if speeds:
            text += f" at {'/'.join(speeds)} MT/s"
        makers = _names(modules, "Manufacturer")
        out.append(text + (f", made by {', '.join(makers)}" if makers else ""))
    for r in rows.get("memory.usage", []):
        total, free = int(r.get("TotalVisibleMemorySize") or 0), int(r.get("FreePhysicalMemory") or 0)
        if total:
            out.append(f"RAM usable: {total / 1024**2:.1f} GB, free now: {free / 1024**2:.1f} GB")
    return out


def gpu(rows: Rows) -> list[str]:
    # The usual Windows field stops at 4 GB, so only the registry value is trusted.
    vram = {r.get("DriverDesc"): r["Bytes"] for r in rows.get("gpu.vram", []) if isinstance(r.get("Bytes"), int)}
    out = []
    for r in rows.get("gpu.gpu", []):
        size = vram.get(r.get("Name"))
        text = f"Graphics: {r.get('Name')}" + (f", {size / GIB:.0f} GB dedicated memory" if size else "")
        out.append(text + (f", driver {r['DriverVersion']}" if r.get("DriverVersion") else ""))
    return out


def storage(rows: Rows) -> list[str]:
    out = []
    for r in rows.get("storage.disks", []):
        kind = " ".join(x for x in (_BUS.get(r.get("BusType")), _MEDIA.get(r.get("MediaType"))) if x)
        text = f"Disk: {str(r.get('FriendlyName')).strip()}, {int(r.get('Size') or 0) / 1e9:.0f} GB"
        health = _HEALTH.get(r.get("HealthStatus"))
        out.append(text + (f" {kind}" if kind else "") + (f", health: {health}" if health else ""))
    for r in rows.get("storage.volumes", []):
        if r.get("Size"):
            free, size = int(r.get("FreeSpace") or 0), int(r["Size"])
            out.append(f"Drive {r['DeviceID']} {free / 1e9:.0f} GB free of {size / 1e9:.0f} GB")
    return out


def battery(rows: Rows) -> list[str]:
    out = []
    for i, bat in enumerate(rows.get("battery.battery", [])):

        def value(name: str, field: str, index: int = i):
            found = rows.get(f"battery.{name}", [])
            return found[index].get(field) if index < len(found) else None

        charging, online = value("status", "Charging"), value("status", "PowerOnline")
        state = "charging" if charging else "plugged in, not charging" if online else "on battery power"
        if not charging and online is None and not value("status", "Discharging"):
            state = "not charging"
        out.append(f"Battery charge: {bat.get('EstimatedChargeRemaining')}%, {state}")
        run = bat.get("EstimatedRunTime")
        # Windows reports a huge placeholder while plugged in.
        if run and run < 6000 and state == "on battery power":
            out.append(f"Estimated time left: {_duration(int(run) * 60)}")
        full, design = value("full", "FullChargedCapacity"), value("design", "DesignedCapacity")
        if full:
            out.append(f"Battery capacity when full: {full / 1000:.1f} Wh")
        if full and design:
            out.append(f"Battery health: {math.floor(full / design * 100)}% of the original {design / 1000:.1f} Wh")
        else:
            out.append("Battery health: unknown (the original capacity cannot be read without administrator rights)")
        if value("cycles", "CycleCount"):
            out.append(f"Battery charge cycles: {value('cycles', 'CycleCount')}")
    return out or ["No battery was found."]


def display(rows: Rows) -> list[str]:
    out = []
    for r in rows.get("display.modes", []):
        if r.get("CurrentHorizontalResolution"):
            text = f"Screen: {r['CurrentHorizontalResolution']} x {r['CurrentVerticalResolution']}"
            out.append(text + (f" at {r['CurrentRefreshRate']} Hz" if r.get("CurrentRefreshRate") else ""))
    for r in rows.get("display.size", []):
        w, h = r.get("MaxHorizontalImageSize"), r.get("MaxVerticalImageSize")
        if w and h:
            out.append(f"Screen size: about {math.hypot(w, h) / 2.54:.0f} inches")
    return out


SECTIONS = {
    "system": system,
    "cpu": cpu,
    "memory": memory,
    "gpu": gpu,
    "storage": storage,
    "battery": battery,
    "display": display,
}


def render(parts: list[str], rows: Rows) -> str:
    lines: list[str] = []
    for part in parts:
        lines += SECTIONS[part](rows) or [f"{part}: not available on this computer"]
    return "\n".join(lines)

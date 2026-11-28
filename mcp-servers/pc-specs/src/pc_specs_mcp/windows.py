"""Read hardware data from Windows (through WSL). Read-only.

Every query below is a fixed string made of Get-* commands and no model or user
text ever reaches PowerShell. Only the listed properties are read: serial numbers,
product keys, user names, computer name and network addresses are never requested.
"""

from __future__ import annotations

import base64
import json
import shutil
import subprocess
from pathlib import Path

_POWERSHELL_FALLBACK = Path("/mnt/c/WINDOWS/System32/WindowsPowerShell/v1.0/powershell.exe")
_STORAGE = "root/Microsoft/Windows/Storage"
_GPU_KEY = r"HKLM:\SYSTEM\CurrentControlSet\Control\Class\{4d36e968-e325-11ce-bfc1-08002be10318}\0*"

# part -> {name: query}
QUERIES: dict[str, dict[str, str]] = {
    "system": {
        "computer": "Get-CimInstance Win32_ComputerSystem | Select-Object Manufacturer,Model",
        "os": "Get-CimInstance Win32_OperatingSystem | Select-Object Caption,BuildNumber,OSArchitecture,"
        "@{n='UptimeSeconds';e={[int64]((Get-Date) - $_.LastBootUpTime).TotalSeconds}}",
        "bios": "Get-CimInstance Win32_BIOS | Select-Object SMBIOSBIOSVersion",
    },
    "cpu": {
        "cpu": "Get-CimInstance Win32_Processor | "
        "Select-Object Name,NumberOfCores,NumberOfLogicalProcessors,MaxClockSpeed,LoadPercentage",
        "npu": "Get-CimInstance Win32_PnPEntity -Filter \"PNPClass='ComputeAccelerator'\" | Select-Object Name",
    },
    "memory": {
        "modules": "Get-CimInstance Win32_PhysicalMemory | "
        "Select-Object Capacity,ConfiguredClockSpeed,SMBIOSMemoryType,Manufacturer",
        "usage": "Get-CimInstance Win32_OperatingSystem | Select-Object FreePhysicalMemory,TotalVisibleMemorySize",
    },
    "gpu": {
        "gpu": "Get-CimInstance Win32_VideoController | Select-Object Name,DriverVersion",
        "vram": f"Get-ItemProperty '{_GPU_KEY}' -ErrorAction SilentlyContinue | "
        "Select-Object DriverDesc,@{n='Bytes';e={$_.'HardwareInformation.qwMemorySize'}}",
    },
    "storage": {
        "disks": f"Get-CimInstance -Namespace {_STORAGE} MSFT_PhysicalDisk | "
        "Select-Object FriendlyName,MediaType,BusType,Size,HealthStatus",
        "volumes": "Get-CimInstance Win32_LogicalDisk -Filter 'DriveType=3' | Select-Object DeviceID,Size,FreeSpace",
    },
    "battery": {
        "battery": "Get-CimInstance Win32_Battery | Select-Object EstimatedChargeRemaining,EstimatedRunTime",
        "status": "Get-CimInstance -Namespace root/wmi BatteryStatus | Select-Object PowerOnline,Charging,Discharging",
        "full": "Get-CimInstance -Namespace root/wmi BatteryFullChargedCapacity | Select-Object FullChargedCapacity",
        # Usually readable by administrators only; left out of the answer when it is not.
        "design": "Get-CimInstance -Namespace root/wmi BatteryStaticData | Select-Object DesignedCapacity",
        "cycles": "Get-CimInstance -Namespace root/wmi BatteryCycleCount | Select-Object CycleCount",
    },
    "display": {
        "modes": "Get-CimInstance Win32_VideoController | "
        "Select-Object CurrentHorizontalResolution,CurrentVerticalResolution,CurrentRefreshRate",
        "size": "Get-CimInstance -Namespace root/wmi WmiMonitorBasicDisplayParams | "
        "Select-Object MaxHorizontalImageSize,MaxVerticalImageSize",
    },
}


class SpecsError(RuntimeError):
    """The specs could not be read."""


def find_powershell() -> str | None:
    found = shutil.which("powershell.exe")
    if found:
        return found
    return str(_POWERSHELL_FALLBACK) if _POWERSHELL_FALLBACK.exists() else None


def build_script(parts: list[str]) -> str:
    lines = [
        "[Console]::OutputEncoding = [Text.Encoding]::UTF8",
        "$ProgressPreference = 'SilentlyContinue'",
        "$ErrorActionPreference = 'Stop'",
        "$r = @{}",
    ]
    for part in parts:
        for name, query in QUERIES[part].items():
            # One failing query must not hide the others.
            lines.append(f"try {{ $r['{part}.{name}'] = @({query}) }} catch {{ $r['{part}.{name}'] = @() }}")
    lines.append("ConvertTo-Json -InputObject $r -Compress -Depth 4")
    return "\n".join(lines)


def collect(parts: list[str]) -> dict[str, list[dict]]:
    """Run the queries of the given parts. Returns rows keyed by 'part.name'."""
    powershell = find_powershell()
    if powershell is None:
        raise SpecsError("Windows PowerShell was not found.")
    encoded = base64.b64encode(build_script(parts).encode("utf-16-le")).decode()
    cmd = [powershell, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=45, check=False)
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise SpecsError("Windows did not answer in time.") from exc
    try:
        data = json.loads(done.stdout.decode("utf-8-sig", errors="replace"))
        return {key: [row for row in rows if isinstance(row, dict)] for key, rows in data.items()}
    except (ValueError, AttributeError, TypeError) as exc:
        raise SpecsError("Windows returned an unreadable answer.") from exc

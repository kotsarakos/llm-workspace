"""Run the fixed PowerShell script on Windows (from WSL) and read its answer."""

from __future__ import annotations

import base64
import json
import logging
import shutil
import subprocess
from pathlib import Path
from typing import Any

log = logging.getLogger("media_control_mcp.windows")

_POWERSHELL_FALLBACK = Path("/mnt/c/WINDOWS/System32/WindowsPowerShell/v1.0/powershell.exe")
_SCRIPT = (Path(__file__).parent / "control.ps1").read_text(encoding="utf-8")
TIMEOUT_SECONDS = 25


class ControlError(RuntimeError):
    """Windows could not do it; the text is shown to the model."""


def find_powershell() -> str:
    found = shutil.which("powershell.exe")
    if found:
        return found
    if _POWERSHELL_FALLBACK.exists():
        return str(_POWERSHELL_FALLBACK)
    raise ControlError("Windows PowerShell not found. Media Control needs WSL on Windows.")


def build_input(request: dict[str, Any]) -> str:
    payload = base64.b64encode(json.dumps(request).encode()).decode()
    return _SCRIPT.replace("@REQUEST@", payload)


def build_command() -> list[str]:
    # The script is too long for a command line, so a short fixed command reads it from standard input.
    loader = "& ([ScriptBlock]::Create([Text.Encoding]::UTF8.GetString([Convert]::FromBase64String([Console]::In.ReadToEnd()))))"
    encoded = base64.b64encode(loader.encode("utf-16-le")).decode()
    return [find_powershell(), "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]


def run(request: dict[str, Any]) -> dict[str, Any]:
    script = base64.b64encode(build_input(request).encode())
    try:
        done = subprocess.run(build_command(), input=script, capture_output=True, timeout=TIMEOUT_SECONDS, check=False)
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise ControlError("Windows did not respond.") from exc
    try:
        answer = json.loads(base64.b64decode(done.stdout.strip(), validate=True))
    except ValueError:
        answer = None
    if done.returncode != 0 or not isinstance(answer, dict):
        log.warning(
            "op=%s failed (exit %s): %s", request["op"], done.returncode, done.stderr.decode(errors="replace")[:500]
        )
        raise ControlError("Windows refused the action (is there an audio device?).")
    return answer

"""List files and folders: names, sizes and dates only. File contents are never opened.

Windows is scanned by a fixed PowerShell script (ten times faster than reading it through
WSL) that takes no input, so no model or user text ever reaches PowerShell. Matching is
done afterwards in Python.
"""

from __future__ import annotations

import base64
import os
import shutil
import subprocess
import time
from dataclasses import dataclass
from pathlib import Path

_POWERSHELL_FALLBACK = Path("/mnt/c/WINDOWS/System32/WindowsPowerShell/v1.0/powershell.exe")
MAX_SECONDS = 20
MAX_ENTRIES = 300_000

# Folders of programs and libraries, never the user's own files. Hidden folders are skipped too.
SKIP_FOLDERS = ("AppData", "node_modules", "site-packages", "__pycache__", "$Recycle.Bin")
SKIP_AT_DRIVE_ROOT = ("Windows", "Program Files", "Program Files (x86)", "ProgramData", "PerfLogs", "Recovery", "Users")
# A folder holding one of these is a Python or conda installation.
SKIP_MARKERS = ("pyvenv.cfg", "conda-meta")


class ScanError(RuntimeError):
    """The files could not be listed."""


@dataclass(frozen=True)
class Entry:
    path: str  # shown to the model: the home folder is shortened, so the user name is not included
    name: str
    is_folder: bool
    size: int
    modified: float
    in_project: bool = False  # inside a git project: code, icons and so on, listed after personal files


@dataclass(frozen=True)
class Scan:
    entries: list[Entry]
    complete: bool


def _ps_list(names: tuple[str, ...]) -> str:
    return "@(" + ",".join("'" + n.replace("'", "''") + "'" for n in names) + ")"


def build_script() -> str:
    script = r"""
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$ProgressPreference = 'SilentlyContinue'
$ErrorActionPreference = 'Stop'
$ignore = [StringComparer]::OrdinalIgnoreCase
$skip = [Collections.Generic.HashSet[string]]::new([string[]]@SKIP@, $ignore)
$rootSkip = [Collections.Generic.HashSet[string]]::new([string[]]@ROOT_SKIP@, $ignore)
$out = [Text.StringBuilder]::new()
$null = $out.Append('PROFILE').Append("`t").Append($env:USERPROFILE).Append("`n")
$stack = [Collections.Generic.Stack[string]]::new()
$drives = [IO.DriveInfo]::GetDrives() | Where-Object { $_.DriveType -eq 'Fixed' -and $_.IsReady }
foreach ($drive in $drives) { $stack.Push($drive.RootDirectory.FullName) }
$stack.Push($env:USERPROFILE)
$watch = [Diagnostics.Stopwatch]::StartNew()
$count = 0
while ($stack.Count -and $watch.Elapsed.TotalSeconds -lt @SECONDS@ -and $count -lt @ENTRIES@) {
  $dir = $stack.Pop()
  $atRoot = $dir.Length -le 3
  if ([IO.File]::Exists("$dir\pyvenv.cfg") -or [IO.Directory]::Exists("$dir\conda-meta")) { continue }
  if ([IO.Directory]::Exists("$dir\.git")) { $null = $out.Append('P').Append("`t`t`t").Append($dir).Append("`n") }
  try {
    foreach ($item in [IO.DirectoryInfo]::new($dir).EnumerateFileSystemInfos()) {
      $attr = [int]$item.Attributes
      if (($attr -band 2) -or $item.Name[0] -eq '.') { continue }
      $isDir = [bool]($attr -band 16)
      if ($isDir) {
        if ($skip.Contains($item.Name) -or ($atRoot -and $rootSkip.Contains($item.Name))) { continue }
        if (($attr -band 1024) -and $item.LinkType) { continue }
        $stack.Push($item.FullName)
      }
      $time = ([DateTimeOffset]$item.LastWriteTimeUtc).ToUnixTimeSeconds()
      $size = if ($isDir) { 0 } else { $item.Length }
      $kind = if ($isDir) { 'D' } else { 'F' }
      $null = $out.Append($kind).Append("`t").Append($size).Append("`t").Append($time).Append("`t").Append($item.FullName).Append("`n")
      $count++
    }
  } catch { }
}
$state = if ($stack.Count) { 'PARTIAL' } else { 'COMPLETE' }
$null = $out.Append('END').Append("`t").Append($state).Append("`n")
[Console]::Out.Write($out.ToString())
"""
    return (
        script.replace("@SKIP@", _ps_list(SKIP_FOLDERS))
        .replace("@ROOT_SKIP@", _ps_list(SKIP_AT_DRIVE_ROOT))
        .replace("@SECONDS@", str(MAX_SECONDS))
        .replace("@ENTRIES@", str(MAX_ENTRIES))
    )


def find_powershell() -> str | None:
    found = shutil.which("powershell.exe")
    if found:
        return found
    return str(_POWERSHELL_FALLBACK) if _POWERSHELL_FALLBACK.exists() else None


def _parents(path: str, sep: str) -> list[str]:
    parts = path.split(sep)
    return [sep.join(parts[:i]) for i in range(1, len(parts))]


def parse_windows(text: str) -> Scan:
    lines = text.lstrip("\ufeff").rstrip("\n").split("\n")  # not splitlines: names may hold odd separators
    if not lines or not lines[0].startswith("PROFILE\t") or not lines[-1].startswith("END\t"):
        raise ScanError("Windows returned an incomplete list.")
    profile = lines[0].split("\t", 1)[1].rstrip("\\")
    entries = []
    projects: set[str] = set()  # a project line comes before the files inside it
    for line in lines[1:-1]:
        fields = line.split("\t", 3)
        if len(fields) != 4:
            continue
        kind, size, modified, path = fields
        if kind == "P":
            projects.add(path)
            continue
        inside = any(parent in projects for parent in _parents(path, "\\"))
        shown = path
        if path.lower().startswith(profile.lower() + "\\"):
            shown = "%USERPROFILE%" + path[len(profile) :]  # works when pasted in File Explorer
        entries.append(Entry(shown, path.rsplit("\\", 1)[-1], kind == "D", int(size), float(modified), inside))
    return Scan(entries, lines[-1] == "END\tCOMPLETE")


def scan_windows(powershell: str) -> Scan:
    encoded = base64.b64encode(build_script().encode("utf-16-le")).decode()
    cmd = [powershell, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]
    try:
        done = subprocess.run(cmd, capture_output=True, timeout=MAX_SECONDS + 25, check=False)
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise ScanError("Windows did not answer in time.") from exc
    return parse_windows(done.stdout.decode("utf-8", errors="replace").replace("\r\n", "\n"))


def scan_home(home: Path, max_seconds: float = MAX_SECONDS, max_entries: int = MAX_ENTRIES) -> Scan:
    """Scan the Linux home folder. Links are not followed, so nothing outside it is listed."""
    deadline = time.monotonic() + max_seconds
    entries: list[Entry] = []
    stack = [(str(home), False)]
    while stack:
        if time.monotonic() > deadline or len(entries) >= max_entries:
            return Scan(entries, False)
        folder, inside = stack.pop()
        if any(os.path.exists(os.path.join(folder, marker)) for marker in SKIP_MARKERS):
            continue
        inside = inside or os.path.isdir(os.path.join(folder, ".git"))
        try:
            items = list(os.scandir(folder))
        except OSError:
            continue
        for item in items:
            try:
                if item.name.startswith(".") or item.is_symlink():
                    continue
                is_folder = item.is_dir(follow_symlinks=False)
                if is_folder and item.name in SKIP_FOLDERS:
                    continue
                info = item.stat(follow_symlinks=False)
            except OSError:
                continue
            if is_folder:
                stack.append((item.path, inside))
            shown = "~/" + os.path.relpath(item.path, home)
            entries.append(Entry(shown, item.name, is_folder, 0 if is_folder else info.st_size, info.st_mtime, inside))
    return Scan(entries, True)


def scan_all() -> Scan:
    home = scan_home(Path.home())
    powershell = find_powershell()
    if powershell is None:
        return home
    windows = scan_windows(powershell)
    return Scan(windows.entries + home.entries, windows.complete and home.complete)

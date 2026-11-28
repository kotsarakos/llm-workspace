"""Show a desktop notification: Windows toast (from WSL) or notify-send (Linux).

The PowerShell script is fixed. Title and message travel base64-encoded and are
added to the toast as XML text nodes, so they cannot inject commands or markup.
"""

from __future__ import annotations

import base64
import html
import logging
import shutil
import subprocess
from pathlib import Path

log = logging.getLogger("notifications_mcp.notifier")

_POWERSHELL_FALLBACK = Path("/mnt/c/WINDOWS/System32/WindowsPowerShell/v1.0/powershell.exe")

# Toasts need a registered app id; Windows PowerShell's own id avoids touching the registry.
_TOAST_SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$null = [Windows.UI.Notifications.ToastNotificationManager, Windows.UI.Notifications, ContentType = WindowsRuntime]
$null = [Windows.Data.Xml.Dom.XmlDocument, Windows.Data.Xml.Dom, ContentType = WindowsRuntime]
function Decode($b) { [Text.Encoding]::UTF8.GetString([Convert]::FromBase64String($b)) }
$xml = New-Object Windows.Data.Xml.Dom.XmlDocument
$xml.LoadXml('<toast duration="long"><visual><binding template="ToastGeneric"><text/><text/></binding></visual><audio src="ms-winsoundevent:Notification.Reminder"/></toast>')
$nodes = $xml.GetElementsByTagName('text')
$null = $nodes.Item(0).AppendChild($xml.CreateTextNode((Decode '@TITLE@')))
$null = $nodes.Item(1).AppendChild($xml.CreateTextNode((Decode '@MESSAGE@')))
$id = '{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\WindowsPowerShell\v1.0\powershell.exe'
$notifier = [Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id)
# Setting is empty until the app id has shown its first toast, so only an explicit Disabled* counts.
if ("$($notifier.Setting)" -like 'Disabled*') { exit 3 }
$toast = New-Object Windows.UI.Notifications.ToastNotification $xml
$toast.Tag = [Guid]::NewGuid().ToString('N').Substring(0, 16)
$notifier.Show($toast)
# Windows drops the toast if this process exits too early, so wait until it is recorded.
for ($i = 0; $i -lt 25; $i++) {
  Start-Sleep -Milliseconds 200
  $seen = [Windows.UI.Notifications.ToastNotificationManager]::History.GetHistory($id) | Where-Object { $_.Tag -eq $toast.Tag }
  if ($seen) { Start-Sleep -Milliseconds 500; exit 0 }
}
exit 4
"""


_EXIT_DISABLED = 3


class NotifyError(RuntimeError):
    """The notification could not be shown."""


def _find_powershell() -> str | None:
    found = shutil.which("powershell.exe")
    if found:
        return found
    return str(_POWERSHELL_FALLBACK) if _POWERSHELL_FALLBACK.exists() else None


def _clean(text: str) -> str:
    """Drop control characters, which are not allowed in toast XML."""
    return "".join(c for c in text if c in "\n\t" or c.isprintable())


def build_command(title: str, message: str) -> list[str]:
    title, message = _clean(title), _clean(message)
    powershell = _find_powershell()
    if powershell:

        def b64(text: str) -> str:
            return base64.b64encode(text.encode()).decode()

        script = _TOAST_SCRIPT.replace("@TITLE@", b64(title)).replace("@MESSAGE@", b64(message))
        encoded = base64.b64encode(script.encode("utf-16-le")).decode()
        return [powershell, "-NoProfile", "-NonInteractive", "-EncodedCommand", encoded]
    notify_send = shutil.which("notify-send")
    if notify_send:
        # The body may be rendered as markup, so escape it.
        return [notify_send, "--app-name=llm-workspace", "--", title, html.escape(message, quote=False)]
    raise NotifyError("No notification system found (needs Windows through WSL, or notify-send on Linux).")


def show(title: str, message: str) -> None:
    try:
        done = subprocess.run(build_command(title, message), capture_output=True, timeout=20, check=False)
    except (subprocess.TimeoutExpired, OSError) as exc:
        raise NotifyError("The desktop did not respond.") from exc
    if done.returncode == _EXIT_DISABLED:
        raise NotifyError("Notifications are turned off in Windows settings.")
    if done.returncode != 0:
        log.warning("notification failed (exit %s): %s", done.returncode, done.stderr.decode(errors="replace")[:500])
        raise NotifyError("The desktop refused the notification.")

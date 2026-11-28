import base64
import subprocess

import pytest

from notifications_mcp import notifier
from notifications_mcp.notifier import NotifyError

EVIL = "'; Remove-Item C:\\ -Recurse; $(calc) `\" <b>@MESSAGE@"


def script_of(cmd):
    return base64.b64decode(cmd[-1]).decode("utf-16-le")


def test_text_cannot_inject_powershell(monkeypatch):
    monkeypatch.setattr(notifier, "_find_powershell", lambda: "powershell.exe")
    script = script_of(notifier.build_command("t", EVIL))
    assert "Remove-Item" not in script and "calc" not in script
    assert base64.b64encode(EVIL.encode()).decode() in script


def test_control_characters_are_removed():
    assert notifier._clean("a\x00\x1bb\nγ") == "ab\nγ"


def test_linux_uses_notify_send(monkeypatch):
    monkeypatch.setattr(notifier, "_find_powershell", lambda: None)
    monkeypatch.setattr(notifier.shutil, "which", lambda _n: "/usr/bin/notify-send")
    assert notifier.build_command("-t", "<b>")[-3:] == ["--", "-t", "&lt;b&gt;"]


def test_no_notification_system(monkeypatch):
    monkeypatch.setattr(notifier, "_find_powershell", lambda: None)
    monkeypatch.setattr(notifier.shutil, "which", lambda _n: None)
    with pytest.raises(NotifyError, match="No notification system"):
        notifier.build_command("t", "m")


@pytest.mark.parametrize(("code", "expected"), [(3, "turned off"), (1, "refused")])
def test_failures_are_short(monkeypatch, code, expected):
    monkeypatch.setattr(notifier, "build_command", lambda *_a: ["x"])
    monkeypatch.setattr(
        notifier.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(a, code, b"", b"secret turned off")
    )
    with pytest.raises(NotifyError, match=expected) as err:
        notifier.show("t", "m")
    assert "secret" not in str(err.value)


def test_timeout(monkeypatch):
    def slow(*_a, **_k):
        raise subprocess.TimeoutExpired("x", 1)

    monkeypatch.setattr(notifier, "build_command", lambda *_a: ["x"])
    monkeypatch.setattr(notifier.subprocess, "run", slow)
    with pytest.raises(NotifyError):
        notifier.show("t", "m")

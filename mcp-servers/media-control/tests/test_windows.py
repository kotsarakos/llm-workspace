import base64
import json
import subprocess

import pytest

from media_control_mcp import windows
from media_control_mcp.windows import ControlError, build_command, build_input, run


@pytest.fixture(autouse=True)
def powershell(monkeypatch):
    monkeypatch.setattr(windows, "find_powershell", lambda: "powershell.exe")


def reply(monkeypatch, stdout=b"", code=0):
    calls = []

    def fake(cmd, **kwargs):
        calls.append((cmd, kwargs))
        return subprocess.CompletedProcess(cmd, code, stdout, b"private detail")

    monkeypatch.setattr(windows.subprocess, "run", fake)
    return calls


def encode(value):
    return base64.b64encode(json.dumps(value).encode())


@pytest.mark.parametrize("text", ["'; Stop-Computer; '", "$(calc)", "`n", "'@\ncalc\n@'", "Ελληνικά"])
def test_request_is_only_data(text):
    script = build_input({"op": "volume", "app": text})
    assert text not in script
    line = next(x for x in script.splitlines() if x.startswith("$request ="))
    payload = line.split("FromBase64String('")[1].split("'")[0]
    assert json.loads(base64.b64decode(payload))["app"] == text


def test_command_is_always_the_same():
    assert build_command() == build_command()
    assert len(" ".join(build_command())) < 2000


def test_script_cannot_run_other_things():
    script = windows._SCRIPT
    for word in ("Invoke-Expression", "iex ", "Stop-Computer", "Restart-Computer", "Stop-Process"):
        assert word.lower() not in script.lower()
    # It opens exactly one thing, right after checking the address.
    assert script.count("Start-Process") == 1
    check, opened = script.split("Start-Process")
    assert "throw 'address not allowed' }" in check.splitlines()[-2] and opened.startswith(" $request.url")


def test_answer_is_read(monkeypatch):
    calls = reply(monkeypatch, encode({"done": True, "title": "Τραγούδι"}) + b"\r\n")
    assert run({"op": "lock"})["title"] == "Τραγούδι"
    assert calls[0][1]["timeout"] and not calls[0][1].get("shell")


@pytest.mark.parametrize("stdout, code", [(b"", 1), (b"not base64!", 0), (encode([1]), 0), (encode({"a": 1}), 1)])
def test_bad_answers(monkeypatch, stdout, code):
    reply(monkeypatch, stdout, code)
    with pytest.raises(ControlError) as err:
        run({"op": "status"})
    assert "private detail" not in str(err.value)


def test_timeout(monkeypatch):
    def fake(cmd, **kwargs):
        raise subprocess.TimeoutExpired(cmd, 1)

    monkeypatch.setattr(windows.subprocess, "run", fake)
    with pytest.raises(ControlError, match="did not respond"):
        run({"op": "status"})

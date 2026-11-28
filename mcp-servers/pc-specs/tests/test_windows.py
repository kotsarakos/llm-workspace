import json
import re
import subprocess

import pytest

from pc_specs_mcp import windows
from pc_specs_mcp.report import SECTIONS
from pc_specs_mcp.windows import QUERIES, SpecsError, build_script, collect


def fake_run(monkeypatch, stdout=b"", error=None):
    def run(*args, **_kwargs):
        if error:
            raise error
        return subprocess.CompletedProcess(args, 0, stdout, b"")

    monkeypatch.setattr(windows, "find_powershell", lambda: "powershell.exe")
    monkeypatch.setattr(windows.subprocess, "run", run)


def test_script_only_reads():
    script = build_script(list(QUERIES))
    verbs = set(re.findall(r"\b([A-Z][A-Za-z]+)-[A-Z][A-Za-z]+\b", script))
    assert verbs == {"Get", "Select", "ConvertTo"}
    assert not re.search(r"[^2]>|\bInvoke|CimMethod|\.Put\(|\biex\b|Out-File|&", script)


def test_no_identifying_data_is_requested():
    script = build_script(list(QUERIES)).lower()
    for word in ("serial", "uuid", "username", "registereduser", "macaddress", "ipaddress", "productkey", "dnshost"):
        assert word not in script


def test_every_section_has_queries():
    assert set(QUERIES) == set(SECTIONS)


def test_collect_parses_rows(monkeypatch):
    fake_run(monkeypatch, b"\xef\xbb\xbf" + json.dumps({"cpu.cpu": [{"Name": "X"}], "cpu.npu": []}).encode())
    assert collect(["cpu"]) == {"cpu.cpu": [{"Name": "X"}], "cpu.npu": []}


@pytest.mark.parametrize("stdout", [b"", b"not json", b"[1]", b'{"a": null}'])
def test_unreadable_answers(monkeypatch, stdout):
    fake_run(monkeypatch, stdout)
    with pytest.raises(SpecsError):
        collect(["cpu"])


def test_timeout(monkeypatch):
    fake_run(monkeypatch, error=subprocess.TimeoutExpired("x", 1))
    with pytest.raises(SpecsError):
        collect(["cpu"])

import os
import re
import subprocess

import pytest

from file_finder_mcp import scan
from file_finder_mcp.config import Settings
from file_finder_mcp.scan import ScanError, build_script, parse_windows, scan_home


def test_script_only_reads():
    script = build_script()
    assert set(re.findall(r"\b([A-Z][a-z]+)-[A-Z][A-Za-z]+\b", script)) == {"Where"}
    forbidden = r"Delete|Move|Copy|Create|WriteAll|ReadAll|OpenRead|StreamReader|Get-Content|Invoke|iex|Start-"
    assert not re.search(forbidden, script)


def test_script_takes_no_input():
    assert "@" not in re.sub(r"@\(", "", build_script())  # every placeholder is filled


def test_parse_hides_the_user_name():
    text = "PROFILE\tC:\\Users\\someone\nF\t10\t100\tC:\\Users\\someone\\Documents\\cv.pdf\nD\t0\t5\tD:\\Work\nEND\tCOMPLETE"
    result = parse_windows(text)
    assert [e.path for e in result.entries] == ["%USERPROFILE%\\Documents\\cv.pdf", "D:\\Work"]
    assert result.entries[0].name == "cv.pdf" and result.entries[0].size == 10
    assert result.entries[1].is_folder and result.complete


def test_odd_separators_in_names():
    text = "PROFILE\tC:\\Users\\a\nF\t1\t1\tD:\\x\u2028y.txt\nEND\tCOMPLETE\n"
    assert parse_windows(text).entries[0].name == "x\u2028y.txt"


def test_partial_scan_is_reported():
    assert not parse_windows("PROFILE\tC:\\Users\\a\nEND\tPARTIAL").complete


@pytest.mark.parametrize("text", ["", "PROFILE\tC:\\Users\\a", "garbage\nEND\tCOMPLETE"])
def test_incomplete_output(text):
    with pytest.raises(ScanError):
        parse_windows(text)


def test_timeout(monkeypatch):
    def slow(*_args, **_kwargs):
        raise subprocess.TimeoutExpired("x", 1)

    monkeypatch.setattr(scan.subprocess, "run", slow)
    with pytest.raises(ScanError):
        scan.scan_windows("powershell.exe")


def test_home_scan_skips_hidden_libraries_and_links(tmp_path):
    home, outside = tmp_path / "home", tmp_path / "outside"
    for folder in (home / "docs", home / ".ssh", home / "node_modules", home / "venv", outside):
        folder.mkdir(parents=True)
    for file in (
        home / "docs/cv.pdf",
        home / ".env",
        home / ".ssh/id_rsa",
        home / "node_modules/x.js",
        home / "venv/pyvenv.cfg",
        home / "venv/lib.py",
        outside / "secret.txt",
    ):
        file.write_text("x")
    os.symlink(outside, home / "link")
    names = {e.name for e in scan_home(home).entries}
    assert names == {"docs", "cv.pdf", "venv"}
    assert "~/docs/cv.pdf" in {e.path for e in scan_home(home).entries}


def test_home_scan_limits(tmp_path):
    (tmp_path / "a").mkdir()
    (tmp_path / "a/b").mkdir()
    assert not scan_home(tmp_path, max_entries=1).complete
    assert not scan_home(tmp_path, max_seconds=-1).complete


def test_defaults_need_no_configuration():
    settings = Settings(_env_file=None)
    assert (settings.file_finder_mcp_host, settings.file_finder_mcp_port) == ("127.0.0.1", 8770)


def test_files_in_git_projects_are_marked(tmp_path):
    (tmp_path / "repo/.git").mkdir(parents=True)
    (tmp_path / "repo/src").mkdir()
    (tmp_path / "repo/src/icon.png").write_text("x")
    (tmp_path / "photo.png").write_text("x")
    marks = {e.name: e.in_project for e in scan_home(tmp_path).entries}
    assert marks["icon.png"] and not marks["photo.png"]
    rows = ["P\t\t\tD:\\repo", "F\t1\t1\tD:\\repo\\src\\icon.png", "F\t1\t1\tD:\\repo2\\photo.png"]
    text = "\n".join(["PROFILE\tC:\\Users\\a", *rows, "END\tCOMPLETE"])
    assert [e.in_project for e in parse_windows(text).entries] == [True, False]

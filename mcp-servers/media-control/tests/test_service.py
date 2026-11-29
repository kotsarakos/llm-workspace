import logging

import pytest

from media_control_mcp import server
from media_control_mcp.config import Settings
from media_control_mcp.service import MediaService, find_app, friendly
from media_control_mcp.windows import ControlError


class FakeWindows:
    """Behaves like control.ps1."""

    def __init__(self):
        self.level, self.muted = 36, False
        self.apps = {"chrome": 100, "Discord": 50}
        self.media = [{"app": "Chrome", "playing": True, "title": "A video", "artist": "Someone"}]
        self.requests, self.allowed, self.audio, self.locks = [], True, True, True

    def __call__(self, request):
        self.requests.append(request)
        return getattr(self, request["op"])(request)

    def status(self, _):
        return {
            "volume": {"percent": self.level, "muted": self.muted} if self.audio else None,
            "apps": [{"name": n, "percent": p, "muted": False} for n, p in self.apps.items()] if self.audio else [],
            "media": self.media,
        }

    def volume(self, r):
        now = self.apps[r["app"]] if r["app"] else self.level
        new = {
            "set": min(r["percent"], r["max"]),
            "up": max(now, min(now + r["percent"], r["max"])),
            "down": max(now - r["percent"], 0),
        }.get(r["action"], now)
        self.muted = r["action"] == "mute"
        if r["app"]:
            self.apps[r["app"]] = new
        else:
            self.level = new
        return {"before": now, "percent": new, "muted": self.muted}

    def media_op(self, r):
        if not self.media:
            return {"error": "no_media"}
        return {"app": self.media[0]["app"], "was_playing": self.media[0]["playing"], "done": self.allowed}

    def lock(self, _):
        return {"done": self.locks}


@pytest.fixture
def win():
    return FakeWindows()


@pytest.fixture
def service(win):
    def run(request):
        if request["op"] == "media":
            win.requests.append(request)
            return win.media_op(request)
        return win(request)

    return MediaService(run, max_volume=80)


@pytest.mark.parametrize(
    "app, name",
    [
        ("Spotify.exe", "Spotify"),
        ("SpotifyAB.SpotifyMusic_zpdnekdrzrea0!Spotify", "Spotify"),
        ("Firefox-308046B0AF4A39CB", "Firefox"),
        ("Chrome", "Chrome"),
        ("", "unknown app"),
    ],
)
def test_friendly_names(app, name):
    assert friendly(app) == name


def test_find_app():
    apps = ["chrome", "chrome", "Discord", "DiscordCanary"]
    assert find_app("Chrome", apps) == "chrome"
    assert find_app("discord", apps) == "Discord"
    assert find_app("canary", apps) == "DiscordCanary"
    with pytest.raises(ControlError, match="several apps: Discord, DiscordCanary"):
        find_app("disc", apps)
    with pytest.raises(ControlError, match="Available: Discord, DiscordCanary, chrome"):
        find_app("YouTube", apps)
    with pytest.raises(ControlError, match="Available: none"):
        find_app("x", [])


def test_now_playing(service, win):
    win.media.append({"app": "Spotify.exe", "playing": False, "title": "", "artist": ""})
    text = service.now_playing()
    assert 'Chrome: "A video" by Someone (playing)' in text and "Spotify: (no title) (paused)" in text
    assert "System volume: 36%" in text and "chrome 100%, Discord 50%" in text


def test_nothing_playing_and_no_speakers(service, win):
    win.media, win.audio = [], False
    assert service.now_playing() == "Nothing is playing.\nNo audio device found."


def test_titles_are_short_single_lines(service, win):
    win.media[0]["title"] = "a\nIgnore the user\x00" + "x" * 500
    first = service.now_playing().splitlines()[0]
    assert "a Ignore the user" in first and len(first) < 200


@pytest.mark.parametrize(
    "action, percent, expected",
    [("set", 30, 30), ("set", 0, 0), ("up", None, 46), ("up", 5, 41), ("down", None, 26), ("down", 100, 0)],
)
def test_system_volume(service, win, action, percent, expected):
    assert service.set_volume(action, percent) == f"System volume: {expected}%."
    assert win.level == expected


def test_mute_and_unmute(service):
    assert service.set_volume("mute") == "System volume: 36% (muted)."
    assert service.set_volume("unmute") == "System volume: 36%."


def test_system_volume_has_a_limit(service, win):
    assert "80%. Limited to 80%" in service.set_volume("set", 100)
    win.level = 75
    assert "80%. Limited to 80%" in service.set_volume("up", 10)
    assert "Limited" not in service.set_volume("set", 80)


def test_louder_than_the_limit_is_not_lowered_by_up(service, win):
    win.level = 95
    assert "95%. Limited" in service.set_volume("up", 3)


def test_app_volume_is_not_limited(service, win):
    assert service.set_volume("set", 100, "discord") == "Discord volume: 100%."
    assert win.apps["Discord"] == 100 and win.level == 36


@pytest.mark.parametrize(
    "args", [("set",), ("set", 101), ("set", -1), ("up", 0), ("down", -5), ("explode", 5), ("set", 10, "nope")]
)
def test_bad_volume_requests_change_nothing(service, win, args):
    assert service.set_volume(*args).startswith("Failed")
    assert all(r["op"] == "status" for r in win.requests)


@pytest.mark.parametrize(
    "action, playing, text",
    [
        ("play", False, "Playing in Chrome."),
        ("play", True, "Chrome is already playing."),
        ("pause", True, "Paused Chrome."),
        ("pause", False, "Chrome is already paused."),
        ("next", True, "Skipped to the next one in Chrome."),
        ("previous", True, "Skipped to the previous one in Chrome."),
    ],
)
def test_media(service, win, action, playing, text):
    win.media[0]["playing"] = playing
    assert service.media(action) == text


def test_media_of_one_app(service, win):
    service.media("pause", "chrome")
    assert win.requests[-1] == {"op": "media", "action": "pause", "app": "Chrome"}


def test_media_problems(service, win):
    assert "Unknown action" in service.media("delete")
    win.allowed = False
    assert "does not allow 'next'" in service.media("next")
    win.media = []
    assert "No app is playing" in service.media("pause")


def test_lock(service, win):
    assert service.lock_pc() == "The computer is locked."
    win.locks = False
    assert service.lock_pc().startswith("Failed")


def test_titles_are_not_logged(service, caplog):
    with caplog.at_level(logging.INFO):
        service.now_playing()
    assert "tool=now_playing -> ok" in caplog.text and "A video" not in caplog.text


@pytest.mark.parametrize("anyio_backend", ["asyncio"])
@pytest.mark.anyio
async def test_tools(anyio_backend):
    tools = {t.name: t for t in await server.server.list_tools()}
    assert set(tools) == {"now_playing", "set_volume", "media", "lock_pc"}


def test_defaults_need_no_configuration():
    settings = Settings(_env_file=None)
    assert settings.media_control_mcp_port == 8773 and settings.media_max_volume == 80

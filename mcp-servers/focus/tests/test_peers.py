import ast
from pathlib import Path

import pytest
from mcp.server.mcpserver import MCPServer

from focus_mcp import peers as peers_module
from focus_mcp.peers import PeerError, Peers

SERVERS = Path(__file__).resolve().parents[2]


class Fakes:
    def __init__(self):
        self.calls = []
        self.playing = "Song - Artist (playing on My-PC)"
        self.spotify, self.notifications = MCPServer(name="spotify"), MCPServer(name="notifications")

        @self.spotify.tool()
        def play_music(query: str, kind: str = "track") -> str:
            self.calls.append(("play_music", query, kind))
            return "Failed: no internet" if query == "fail" else f"Playing {query}."

        @self.spotify.tool()
        def now_playing() -> str:
            return self.playing

        @self.spotify.tool()
        def playback(action: str) -> str:
            self.calls.append(("playback", action))
            return "Paused."

        @self.notifications.tool()
        def notify(message: str) -> str:
            self.calls.append(("notify", message))
            return "Notification sent."


@pytest.fixture
def fakes():
    return Fakes()


@pytest.fixture
def peers(fakes):
    return Peers(fakes.spotify, fakes.notifications)


def test_play_and_notify_over_mcp(peers, fakes):
    assert peers.play("jazz") == "Playing jazz."
    peers.notify("Done")
    assert peers.can_notify()
    assert fakes.calls == [("play_music", "jazz", "playlist"), ("notify", "Done")]


def test_failure_text_becomes_an_error(peers):
    with pytest.raises(PeerError, match="^no internet$"):
        peers.play("fail")


@pytest.mark.parametrize(
    "state, paused",
    [
        ("Song - Artist (playing on My-PC)", True),
        ("Song - Artist (paused on My-PC)", False),
        ("Nothing is playing right now.", False),
        ("I can only see what is playing once the Spotify API is connected.", False),
    ],
)
def test_pause_only_what_is_playing(peers, fakes, state, paused):
    fakes.playing = state
    peers.pause()
    assert (("playback", "pause") in fakes.calls) is paused


def test_unknown_tool_is_an_error(fakes):
    with pytest.raises(PeerError):
        peers_module.call(fakes.notifications, "missing")


def test_server_that_is_down():
    down = Peers("http://127.0.0.1:9/mcp", "http://127.0.0.1:9/mcp")
    with pytest.raises(PeerError, match="not responding"):
        down.notify("x")
    assert not down.can_notify()


def tool_arguments(server: str) -> dict[str, list[str]]:
    source = next((SERVERS / server / "src").glob("*/server.py")).read_text()
    return {n.name: [a.arg for a in n.args.args] for n in ast.parse(source).body if isinstance(n, ast.FunctionDef)}


def test_real_servers_still_have_these_tools():
    spotify, notifications = tool_arguments("spotify"), tool_arguments("notifications")
    assert spotify["play_music"] == ["query", "kind"]
    assert spotify["playback"] == ["action"] and spotify["now_playing"] == []
    assert notifications["notify"] == ["message"]


def test_real_texts_this_server_relies_on():
    source = (SERVERS / "spotify/src/spotify_mcp/service.py").read_text()
    assert 'return f"Playing {item.describe()}"' in source and 'return f"Failed: {exc}"' in source
    api = (SERVERS / "spotify/src/spotify_mcp/web_api.py").read_text()
    assert '({state} on {device})"' in api and 'state = "playing"' in api

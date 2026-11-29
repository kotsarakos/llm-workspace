import re
from pathlib import Path

import pytest
from mcp.client.client import Client

import focus_mcp
from focus_mcp import server
from focus_mcp.config import Settings
from focus_mcp.service import SESSION_KEY, FocusService
from focus_mcp.sessions import SessionStore

CARD = (Path(focus_mcp.__file__).parent / "card.html").read_text(encoding="utf-8")


class FakePeers:
    def play(self, music):
        return "Playing it."

    def pause(self):
        pass

    def can_notify(self):
        return True


def wire(result):
    return result.model_dump(mode="json", by_alias=True, exclude_none=True)


def test_card_loads_nothing_and_never_writes_html():
    assert not re.search(r"<link|\bsrc=|@import|url\(|fetch\(|XMLHttpRequest|WebSocket|sendBeacon|https?:", CARD)
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(", CARD)


def test_card_and_server_agree():
    assert f"'{SESSION_KEY}'" in CARD and f"'{server.STATE_URI}'" in CARD and "'stop_focus'" in CARD


@pytest.mark.parametrize("anyio_backend", ["asyncio"])
@pytest.mark.anyio
async def test_start_read_and_stop_over_mcp(anyio_backend, tmp_path, monkeypatch):
    service = FocusService(SessionStore(tmp_path / "focus.json"), FakePeers(), default_minutes=25, default_music="lofi")
    monkeypatch.setattr(server, "get_service", lambda: service)
    async with Client(server.server) as client:
        tools = {t.name: wire(t) for t in (await client.list_tools()).tools}
        assert set(tools) == {"start_focus", "focus_status", "stop_focus"}
        assert tools["start_focus"]["_meta"]["ui"]["resourceUri"] == server.CARD_URI
        content = wire(await client.read_resource(server.CARD_URI))["contents"][0]
        assert content["mimeType"] == "text/html;profile=mcp-app" and content["text"] == CARD
        assert "csp" not in content.get("_meta", {}).get("ui", {})

        session = wire(await client.call_tool("start_focus", {"minutes": 5}))["_meta"][SESSION_KEY]
        state = wire(await client.read_resource(server.STATE_URI))["contents"][0]
        assert state["mimeType"] == "application/json" and session["id"] in state["text"]
        await client.call_tool("stop_focus", {"session_id": session["id"]})
    assert service.state() == "{}"


def test_defaults_need_no_configuration():
    settings = Settings(_env_file=None)
    assert settings.focus_mcp_port == 8772 and settings.focus_mcp_host == "127.0.0.1"
    assert settings.spotify_url == "http://127.0.0.1:8765/mcp"


def test_ports_of_the_other_servers_follow_the_settings(monkeypatch):
    monkeypatch.setenv("NOTIFICATIONS_MCP_PORT", "9001")
    assert Settings(_env_file=None).notifications_url == "http://127.0.0.1:9001/mcp"

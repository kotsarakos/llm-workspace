import logging
import re
from pathlib import Path

import pytest
from mcp.client.client import Client

import email_mcp
from email_mcp import server
from email_mcp.config import Settings
from email_mcp.service import DRAFT_KEY, draft_email

CARD = (Path(email_mcp.__file__).parent / "card.html").read_text(encoding="utf-8")


def make(tmp_path, to="a@example.com", subject="Hi", body="Text", cc=""):
    return draft_email(to, subject, body, cc, tmp_path / "contacts.txt")


def wire(result):
    return result.model_dump(mode="json", by_alias=True, exclude_none=True)


def test_card_gets_the_draft_and_the_model_does_not(tmp_path):
    (tmp_path / "contacts.txt").write_text("George = hidden@example.com")
    result = wire(make(tmp_path, to="George", cc="b@example.com"))
    assert result["_meta"][DRAFT_KEY] == {
        "to": ["hidden@example.com"],
        "cc": ["b@example.com"],
        "subject": "Hi",
        "body": "Text",
    }
    assert "NOT been sent" in result["content"][0]["text"]
    assert "hidden" not in str(result["content"]) and "structuredContent" not in result


def test_bad_draft_shows_no_card(tmp_path):
    result = wire(make(tmp_path, to="nobody"))
    assert result["isError"] and "_meta" not in result
    assert "Ask the user" in result["content"][0]["text"]


def test_nothing_personal_is_logged(tmp_path, caplog):
    with caplog.at_level(logging.INFO):
        make(tmp_path, subject="Private subject", body="Private body")
    assert "tool=draft_email -> ok" in caplog.text
    assert "example.com" not in caplog.text and "Private" not in caplog.text


def test_no_code_can_send_email_or_run_commands():
    source = "".join(p.read_text() for p in Path(email_mcp.__file__).parent.glob("*.py"))
    assert not re.search(r"smtplib|imaplib|poplib|subprocess|import (httpx|requests|socket|urllib)", source)


def test_card_loads_nothing_and_never_writes_html():
    assert not re.search(r"<link|\bsrc=|@import|url\(|fetch\(|XMLHttpRequest|WebSocket|sendBeacon", CARD)
    assert not re.search(r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|\beval\(", CARD)
    assert set(re.findall(r"https?://([a-z.]+)", CARD)) == {"mail.google.com", "outlook.live.com"}


def test_card_and_server_agree():
    assert f"'{DRAFT_KEY}'" in CARD


@pytest.mark.parametrize("anyio_backend", ["asyncio"])
@pytest.mark.anyio
async def test_tool_is_linked_to_the_card(anyio_backend):
    async with Client(server.server) as client:
        tool = wire((await client.list_tools()).tools[0])
        assert tool["_meta"]["ui"]["resourceUri"] == server.CARD_URI
        content = wire(await client.read_resource(server.CARD_URI))["contents"][0]
        assert content["mimeType"] == "text/html;profile=mcp-app" and content["text"] == CARD
        assert "csp" not in content.get("_meta", {}).get("ui", {})
        result = wire(await client.call_tool("draft_email", {"to": "a@example.com", "subject": "S", "body": "B"}))
        assert result["_meta"][DRAFT_KEY]["to"] == ["a@example.com"]


def test_defaults_need_no_configuration():
    assert Settings(_env_file=None).email_mcp_port == 8771
